"""A cap on stored documents keeps the free database tier from filling up (D-070)."""

import httpx
import pytest

from search_api.summaries import SummaryResult
from search_api.summaries.fake import FakeSummarizer
from tests.unit.wiring import make_app

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
MEMO = {"title": "Memo", "content": "Quarterly review notes."}
DOCUMENT_LIMIT = {
    "type": "about:blank",
    "title": "Document limit reached",
    "status": 409,
    "detail": "This workspace stores at most its configured number of documents. "
    "Delete one to make room.",
}


@pytest.fixture
def summarizer() -> FakeSummarizer:
    return FakeSummarizer(SummaryResult(summary="Notes.", source="extractive", tags=[]))


@pytest.fixture
async def capped(summarizer):
    app = make_app(summarizer=summarizer, max_documents=1)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        yield api


async def test_a_document_beyond_the_cap_is_a_409_problem_until_one_is_deleted(capped):
    john = (await capped.post("/clients", json=JOHN)).json()["id"]
    first = await capped.post(f"/clients/{john}/documents", json=MEMO)
    assert first.status_code == 201

    refused = await capped.post(f"/clients/{john}/documents", json=MEMO)
    assert refused.status_code == 409
    assert refused.headers["Content-Type"] == "application/problem+json"
    assert refused.json() == DOCUMENT_LIMIT
    assert len((await capped.get(f"/clients/{john}/documents")).json()) == 1

    assert (await capped.delete(f"/documents/{first.json()['id']}")).status_code == 204
    assert (await capped.post(f"/clients/{john}/documents", json=MEMO)).status_code == 201


async def test_a_refused_document_costs_no_summary_call(capped, summarizer):
    john = (await capped.post("/clients", json=JOHN)).json()["id"]
    await capped.post(f"/clients/{john}/documents", json=MEMO)

    await capped.post(f"/clients/{john}/documents", json=MEMO)

    assert len(summarizer.calls) == 1


async def test_an_unknown_client_is_still_a_404_when_the_store_is_full(capped):
    john = (await capped.post("/clients", json=JOHN)).json()["id"]
    await capped.post(f"/clients/{john}/documents", json=MEMO)

    response = await capped.post("/clients/unknown/documents", json=MEMO)
    assert response.status_code == 404
