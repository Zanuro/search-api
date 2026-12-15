"""Resumable imports. Only a worker holding the current lease may publish a document."""

import asyncio
import logging
from datetime import UTC, datetime
from time import monotonic
from typing import Literal, Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from search_api.documents.chunker import chunk
from search_api.documents.repository import Chunks
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound, DatabaseUnavailable, EmbeddingUnavailable
from search_api.embeddings import Embedder
from search_api.summaries import Summarizer
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.uploads.extract import UploadError

logger = logging.getLogger(__name__)
BATCH = 32
MAX_FAILURES = 3


class Progress(BaseModel):
    id: UUID
    status: Literal["receiving", "pending", "processing", "ready", "failed"]
    completed: int = 0
    total: int = 0


class Job(BaseModel):
    id: UUID
    client_id: UUID
    title: str
    content: str
    total: int
    pdf_page_starts: list[int] = Field(default_factory=list)
    completed: int = 0
    lease: UUID | None = None
    failures: int = 0

    @classmethod
    def new(
        cls, owner: UUID, title: str, content: str, *, pdf_page_starts: list[int] | None = None
    ) -> "Job":
        return cls(
            id=uuid4(),
            client_id=owner,
            title=title,
            content=content,
            total=len(chunk(title, content)),
            pdf_page_starts=pdf_page_starts or [],
        )

    def progress(self) -> Progress:
        state = Progress(id=self.id, status="pending", completed=self.completed, total=self.total)
        if self.failures >= MAX_FAILURES:
            state.status = "failed"
        elif self.lease:
            state.status = "processing"
        return state


class UploadStore(Protocol):
    async def part(
        self, owner: UUID, key: UUID | None, index: int, count: int, name: str, data: bytes
    ) -> UUID | bytes: ...
    async def enqueue(self, job: Job) -> None: ...
    async def claim(self, key: UUID) -> Job | None: ...
    async def status(self, key: UUID) -> Progress | None: ...
    async def append(self, job: Job, batch: Chunks) -> bool: ...
    async def finish(self, job: Job, doc: Document) -> None: ...
    async def release(self, job: Job, failed: bool) -> None: ...
    async def recover(self) -> UUID | None: ...


def conflict() -> UploadError:
    return UploadError(409, "Unexpected or expired upload part. Start the upload again.")


async def summary_input(content: str) -> str:
    """Select facts across long sections before one bounded generation request."""
    if len(content) <= 12000:
        return content
    extractor = ExtractiveSummarizer()
    # Prefer word boundaries. At most 37 section summaries fit in the generation budget.
    sections = []
    start = 0
    while len(content) - start > 12000:
        end = content.rfind(" ", start + 11000, start + 12000)
        if end < 0:
            end = start + 12000
        sections.append(content[start:end])
        start = end
    sections.append(content[start:])
    return "\n".join(
        [(await extractor.summarize(section)).summary for section in sections if section.strip()]
    )


class Worker:
    def __init__(self, store: UploadStore, embedder: Embedder, summarizer: Summarizer) -> None:
        self.store = store
        self.embedder = embedder
        self.summarizer = summarizer
        self._slots = asyncio.Semaphore(2)

    async def recover_one(self) -> None:
        key = await self.store.recover()
        if key:
            await self.run(key)

    async def maintain(self) -> None:
        """Local Uvicorn only. Hosted recovery has a separate cron invocation."""
        while True:
            try:
                await self.recover_one()
            except DatabaseUnavailable:
                logger.warning("Import recovery postponed until the database is available")
            await asyncio.sleep(60)

    async def run(self, key: UUID) -> None:
        """Fit one invocation. A later status request or maintenance run resumes saved work."""
        try:
            async with self._slots:
                deadline = monotonic() + 35
                for _ in range(MAX_FAILURES):
                    job = await self.store.claim(key)
                    if job is None:
                        return
                    try:
                        await self._process(job, deadline)
                        return
                    except EmbeddingUnavailable:
                        await self.store.release(job, True)
                        if job.failures + 1 >= MAX_FAILURES or monotonic() >= deadline:
                            return
                        await asyncio.sleep(0.25)
        except (DatabaseUnavailable, ClientNotFound) as exc:
            logger.warning("Import interrupted: %s", type(exc).__name__)

    async def _process(self, job: Job, deadline: float) -> None:
        passages = chunk(job.title, job.content)
        while job.completed < job.total:
            texts = passages[job.completed : job.completed + BATCH]
            vectors = await self.embedder.passages(texts)
            if not await self.store.append(job, list(zip(texts, vectors, strict=True))):
                return
            job.completed += len(texts)
            if monotonic() >= deadline:
                await self.store.release(job, False)
                return
        result = await self.summarizer.summarize(await summary_input(job.content))
        doc = Document(
            id=job.id,
            client_id=job.client_id,
            created_at=datetime.now(UTC),
            title=job.title,
            content=job.content,
            pdf_page_starts=job.pdf_page_starts,
            summary=result.summary,
            summary_source=result.source,
            tags=result.tags,
        )
        await self.store.finish(job, doc)
