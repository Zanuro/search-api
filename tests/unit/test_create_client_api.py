"""POST /clients through the HTTP API, backed by the in-memory repository."""

from collections.abc import AsyncIterator
from uuid import UUID

import httpx
import pytest

from search_api.domain.errors import DatabaseUnavailable
from tests.unit.wiring import make_app

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}


@pytest.fixture
async def api() -> AsyncIterator[httpx.AsyncClient]:
    app = make_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_create_client_returns_201_with_location_and_the_stored_client(api):
    response = await api.post("/clients", json=JOHN)

    assert response.status_code == 201
    body = response.json()
    client_id = UUID(body["id"])
    assert client_id.version == 4
    assert response.headers["location"] == f"/clients/{client_id}"
    assert body["first_name"] == "John"
    assert body["last_name"] == "Doe"
    assert body["email"] == "john.doe@neviswealth.com"
    assert body["description"] == ""
    assert body["social_links"] == []
    assert body["created_at"].endswith(("Z", "+00:00"))


async def test_null_description_is_an_empty_string(api):
    # The brief types Client.description as a string: "no description" is "", never null.
    body = (await api.post("/clients", json={**JOHN, "description": None})).json()

    assert body["description"] == ""


async def test_optional_description_and_social_links_are_returned(api):
    payload = {
        **JOHN,
        "description": "Founder of NevisWealth",
        "social_links": ["https://linkedin.com/in/johndoe"],
    }

    body = (await api.post("/clients", json=payload)).json()

    assert body["description"] == "Founder of NevisWealth"
    assert body["social_links"] == ["https://linkedin.com/in/johndoe"]


async def test_each_created_client_gets_its_own_id(api):
    first = (await api.post("/clients", json=JOHN)).json()
    second = (await api.post("/clients", json={**JOHN, "email": "jane@example.com"})).json()

    assert first["id"] != second["id"]


async def test_missing_required_field_is_a_422_problem_naming_the_field(api):
    response = await api.post("/clients", json={"first_name": "John", "last_name": "Doe"})

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == 422
    assert body["title"] == "Invalid request"
    assert {"field": "email", "message": "Field required"} in body["errors"]


async def test_malformed_json_body_is_a_422_problem(api):
    response = await api.post(
        "/clients", content=b"{not json", headers={"content-type": "application/json"}
    )

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["errors"][0]["field"] == "body"


class UnavailableClientRepository:
    """Fake for a database that cannot be reached."""

    async def add(self, client):
        raise DatabaseUnavailable

    async def delete(self, client_id):
        raise DatabaseUnavailable

    async def get(self, client_id):
        raise DatabaseUnavailable


async def test_unreachable_database_is_a_503_problem_without_internals():
    app = make_app(client_repository=UnavailableClientRepository())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        response = await api.post("/clients", json=JOHN)
        deletion = await api.delete("/clients/12345678-1234-4321-b123-123456789012")
        assert deletion.status_code == 503 and deletion.json() == response.json()

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body == {
        "type": "about:blank",
        "title": "Service unavailable",
        "status": 503,
        "detail": "The database is unavailable. Try again shortly.",
    }
