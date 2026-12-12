"""POST /clients/{id}/documents: 201 with the stored document; 404 for unknown clients; 422s.

Also: every document endpoint answers 503 when the database is unreachable.
"""

import asyncio
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest

from search_api.domain.errors import DatabaseUnavailable, EmbeddingUnavailable
from search_api.embeddings import Vector
from search_api.embeddings.fake import FakeEmbedder
from search_api.summaries import SummaryResult, SummaryUnavailable
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.summaries.fake import FakeSummarizer
from search_api.summaries.fallback import FallbackSummarizer
from tests.unit.wiring import make_app

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
UTILITY_BILL = {
    "title": "Utility bill — March 2026",
    "content": "Electricity bill for 12 Harbour Road, London, issued to John Doe.",
}

CLIENT_NOT_FOUND = {
    "type": "about:blank",
    "title": "Client not found",
    "status": 404,
    "detail": "No client exists with this id.",
}


@pytest.fixture
async def john_id(api) -> str:
    return (await api.post("/clients", json=JOHN)).json()["id"]


async def test_document_for_an_existing_client_is_created_with_every_field(api, john_id):
    response = await api.post(f"/clients/{john_id}/documents", json=UTILITY_BILL)

    assert response.status_code == 201
    body = response.json()
    document_id = UUID(body["id"])
    assert document_id.version == 4
    assert response.headers["location"] == f"/documents/{document_id}"
    assert body["client_id"] == john_id
    assert body["title"] == UTILITY_BILL["title"]
    assert body["content"] == UTILITY_BILL["content"]
    assert body["summary"] == UTILITY_BILL["content"]
    assert body["summary_source"] == "extractive"
    assert body["tags"] == []
    created_at = datetime.fromisoformat(body["created_at"])
    assert created_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "client_id",
    [str(uuid4()), "not-a-uuid", "' OR 1=1 --"],
    ids=["unknown-uuid", "word", "sql-ish"],
)
async def test_unknown_or_malformed_client_is_a_404_problem(api, john_id, client_id):
    response = await api.post(f"/clients/{client_id}/documents", json=UTILITY_BILL)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == CLIENT_NOT_FOUND


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"content": UTILITY_BILL["content"]}, "title"),
        ({"title": UTILITY_BILL["title"]}, "content"),
        ({**UTILITY_BILL, "title": "   "}, "title"),
        ({**UTILITY_BILL, "content": " \n\t "}, "content"),
        ({**UTILITY_BILL, "title": "t" * 301}, "title"),
        ({**UTILITY_BILL, "content": "c" * 100_001}, "content"),
    ],
    ids=[
        "missing-title",
        "missing-content",
        "blank-title",
        "blank-content",
        "overlong-title",
        "overlong-content",
    ],
)
async def test_invalid_document_is_a_422_problem_naming_the_field(api, john_id, payload, field):
    response = await api.post(f"/clients/{john_id}/documents", json=payload)

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["title"] == "Invalid request"
    assert [error["field"] for error in body["errors"]] == [field]


async def test_limits_are_inclusive_and_content_is_kept_as_submitted(api, john_id):
    payload = {"title": "  " + "t" * 300 + "  ", "content": "  " + "c" * 99_996 + "  "}

    response = await api.post(f"/clients/{john_id}/documents", json=payload)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "t" * 300
    assert body["content"] == payload["content"]


class UnavailableDocumentRepository:
    """Fake for a database that cannot be reached."""

    async def add(self, document, chunks=()):
        raise DatabaseUnavailable

    async def delete(self, document_id):
        raise DatabaseUnavailable

    async def get(self, document_id):
        raise DatabaseUnavailable

    async def count(self):
        raise DatabaseUnavailable

    async def list_for_client(self, client_id, limit=20, after=None):
        raise DatabaseUnavailable


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/clients/{john_id}/documents"),
        ("DELETE", f"/documents/{uuid4()}"),
        ("GET", f"/documents/{uuid4()}"),
        ("GET", "/clients/{john_id}/documents"),
    ],
    ids=["create", "delete", "get", "list"],
)
async def test_unreachable_database_is_a_503_problem_for_document_endpoints(method, path):
    app = make_app(document_repository=UnavailableDocumentRepository())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        john_id = (await api.post("/clients", json=JOHN)).json()["id"]
        response = await api.request(
            method, path.format(john_id=john_id), json=UTILITY_BILL if method == "POST" else None
        )

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == "The database is unavailable. Try again shortly."


async def test_stores_scripted_summary_once_at_create_and_reuses_it_on_reads():
    scripted = SummaryResult(summary="March invoice.", source="llm", tags=["electricity"])
    summarizer = FakeSummarizer(scripted)
    transport = httpx.ASGITransport(app=make_app(summarizer=summarizer))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        owner = (await api.post("/clients", json=JOHN)).json()["id"]
        created = await api.post(f"/clients/{owner}/documents", json=UTILITY_BILL)
        stored = (await api.get(created.headers["location"])).json()
        [hit] = (await api.get("/search", params={"q": "electricity"})).json()

    assert stored == created.json()
    assert stored["summary"] == hit["document"]["summary"] == scripted.summary
    assert stored["summary_source"] == scripted.source
    assert stored["tags"] == scripted.tags
    assert summarizer.calls == [UTILITY_BILL["content"]]


async def test_slow_primary_times_out_and_upload_still_succeeds(caplog):
    slow = FakeSummarizer(SummaryResult(summary="Late.", source="llm", tags=[]), delay_s=0.1)
    summarizer = FallbackSummarizer(slow, ExtractiveSummarizer(), timeout_s=0.001)
    transport = httpx.ASGITransport(app=make_app(summarizer=summarizer))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        owner = (await api.post("/clients", json=JOHN)).json()["id"]
        created = await api.post(f"/clients/{owner}/documents", json=UTILITY_BILL)

    assert created.status_code == 201
    assert created.json()["summary"] == UTILITY_BILL["content"]
    assert created.json()["summary_source"] == "extractive"
    assert "timeout" in caplog.text
    assert UTILITY_BILL["content"] not in caplog.text


class Overlap:
    """Summary and embedding each wait for the other to start, so running them one after the
    other fails instead of passing."""

    def __init__(self) -> None:
        self.summary = asyncio.Event()
        self.embedding = asyncio.Event()

    async def meet(self, mine: asyncio.Event, other: asyncio.Event) -> None:
        mine.set()
        try:
            async with asyncio.timeout(1):
                await other.wait()
        except TimeoutError:
            raise AssertionError("summary and embedding ran one after the other") from None


class OverlappingSummarizer:
    def __init__(self, overlap: Overlap, result: SummaryResult | None) -> None:
        self._overlap = overlap
        self._result = result

    async def summarize(self, content: str) -> SummaryResult:
        await self._overlap.meet(self._overlap.summary, self._overlap.embedding)
        if self._result is None:
            raise SummaryUnavailable("HTTP 503")
        return self._result


class OverlappingEmbedder(FakeEmbedder):
    def __init__(self, overlap: Overlap) -> None:
        super().__init__()
        self._overlap = overlap

    async def passages(self, texts: list[str]) -> list[Vector]:
        await self._overlap.meet(self._overlap.embedding, self._overlap.summary)
        return await super().passages(texts)


LLM_SUMMARY = SummaryResult(summary="March invoice.", source="llm", tags=["electricity"])


@pytest.mark.parametrize(
    ("primary", "summary", "source"),
    [(LLM_SUMMARY, "March invoice.", "llm"), (None, UTILITY_BILL["content"], "extractive")],
    ids=["summary", "failed-summary-falls-back"],
)
async def test_summary_and_embedding_run_at_the_same_time(primary, summary, source):
    overlap = Overlap()
    summarizer = FallbackSummarizer(
        OverlappingSummarizer(overlap, primary), ExtractiveSummarizer(), timeout_s=5
    )
    app = make_app(summarizer=summarizer, embedder=OverlappingEmbedder(overlap))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        owner = (await api.post("/clients", json=JOHN)).json()["id"]
        created = await api.post(f"/clients/{owner}/documents", json=UTILITY_BILL)
        stored = await api.get(created.headers["location"])
        [hit] = (await api.get("/search", params={"q": "electricity"})).json()

    assert created.status_code == 201
    assert (created.json()["summary"], created.json()["summary_source"]) == (summary, source)
    assert stored.json() == created.json()
    assert hit["document"]["id"] == created.json()["id"]


class StalledSummarizer:
    """A primary that only ends when cancelled, like a slow vendor call."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = False

    async def summarize(self, content: str) -> SummaryResult:
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        raise AssertionError("unreachable")


class UnavailableEmbedder(FakeEmbedder):
    def __init__(self, summarizer: StalledSummarizer) -> None:
        super().__init__()
        self._summarizer = summarizer

    async def passages(self, texts: list[str]) -> list[Vector]:
        async with asyncio.timeout(1):
            await self._summarizer.started.wait()
        raise EmbeddingUnavailable


async def test_a_failed_embedding_fails_the_upload_without_waiting_for_the_summary():
    summarizer = StalledSummarizer()
    app = make_app(summarizer=summarizer, embedder=UnavailableEmbedder(summarizer))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        owner = (await api.post("/clients", json=JOHN)).json()["id"]
        async with asyncio.timeout(2):
            response = await api.post(f"/clients/{owner}/documents", json=UTILITY_BILL)
        listed = await api.get(f"/clients/{owner}/documents")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == "Document embeddings are unavailable. Try again shortly."
    assert summarizer.cancelled
    assert listed.json() == []
