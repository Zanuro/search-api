"""Fake upload store for offline tests."""

from uuid import UUID, uuid4

from search_api.documents.repository import Chunks, DocumentRepository
from search_api.domain.documents import Document
from search_api.uploads.jobs import MAX_FAILURES, Job, Progress, conflict


class MemoryUploads:
    def __init__(self, docs: DocumentRepository) -> None:
        self.docs = docs
        self.jobs: dict[UUID, Job] = {}
        self.batches: dict[UUID, list[tuple[str, list[float]]]] = {}
        self.parts: dict[UUID, tuple[UUID, int, str, list[bytes]]] = {}

    async def part(
        self, owner: UUID, key: UUID | None, index: int, count: int, name: str, data: bytes
    ) -> UUID | bytes:
        if not key:
            key = uuid4()
            self.parts[key] = (owner, count, name, [])
        entry = self.parts.get(key)
        if not entry or entry[:3] != (owner, count, name) or len(entry[3]) != index - 1:
            raise conflict()
        entry[3].append(data)
        if index < count:
            return key
        del self.parts[key]
        return b"".join(entry[3])

    async def enqueue(self, job: Job) -> None:
        self.jobs[job.id] = job.model_copy()
        self.batches[job.id] = []

    async def status(self, key: UUID) -> Progress | None:
        job = self.jobs.get(key)
        return job.progress() if job else None

    async def claim(self, key: UUID) -> Job | None:
        job = self.jobs.get(key)
        if not job or job.lease or job.failures >= MAX_FAILURES:
            return None
        job.lease = uuid4()
        return job.model_copy()

    async def append(self, job: Job, batch: Chunks) -> bool:
        current = self.jobs.get(job.id)
        if current is None or current.lease != job.lease or current.completed != job.completed:
            return False
        self.batches[job.id].extend(batch)
        current.completed += len(batch)
        return True

    async def finish(self, job: Job, doc: Document) -> None:
        current = self.jobs.get(job.id)
        if current and current.lease == job.lease and current.completed == current.total:
            await self.docs.add(doc, self.batches.pop(job.id))
            self.jobs.pop(job.id)

    async def release(self, job: Job, failed: bool) -> None:
        current = self.jobs.get(job.id)
        if current and current.lease == job.lease:
            current.lease = None
            current.failures += int(failed)

    async def recover(self) -> UUID | None:
        return next(
            (job.id for job in self.jobs.values() if job.progress().status == "pending"), None
        )
