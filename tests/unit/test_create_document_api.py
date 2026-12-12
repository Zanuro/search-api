"""POST /clients/{id}/documents: 201 with the stored document; 404 for unknown clients; 422s.

Also: every document endpoint answers 503 when the database is unreachable.
"""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest

from search_api.domain.errors import DatabaseUnavailable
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

    async def get(self, document_id):
        raise DatabaseUnavailable

    async def list_for_client(self, client_id):
        raise DatabaseUnavailable


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/clients/{john_id}/documents"),
        ("GET", f"/documents/{uuid4()}"),
        ("GET", "/clients/{john_id}/documents"),
    ],
    ids=["create", "get", "list"],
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
