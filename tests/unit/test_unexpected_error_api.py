"""An unexpected exception → generic 500 problem; details stay in the server log (D-012)."""

import logging
from collections.abc import AsyncIterator

import httpx
import pytest

from tests.unit.wiring import make_app

INTERNAL = "connection string postgresql://search:s3cret@db/search in a traceback"


class BrokenClientRepository:
    """Fake for a repository that fails in a way nobody planned for."""

    async def add(self, client):
        raise RuntimeError(INTERNAL)

    async def delete(self, client_id):
        raise RuntimeError(INTERNAL)

    async def get(self, client_id):
        raise RuntimeError(INTERNAL)


@pytest.fixture
async def broken_api() -> AsyncIterator[httpx.AsyncClient]:
    app = make_app(client_repository=BrokenClientRepository())
    # The server re-raises after answering (so it gets logged); the client must not.
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_unexpected_error_is_a_generic_500_problem(broken_api):
    response = await broken_api.post(
        "/clients",
        json={"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"},
    )

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal server error",
        "status": 500,
        "detail": "Something went wrong on our side. Try again later.",
    }
    assert "s3cret" not in response.text
    assert "Traceback" not in response.text
    assert (await broken_api.get("/health")).status_code == 200


async def test_unexpected_error_is_logged_with_its_type_and_route(broken_api, caplog):
    caplog.set_level(logging.ERROR)

    await broken_api.get("/clients/5f0c6f0e-8f2e-4a8e-9a7e-2b8f3f2f9c11")

    assert "unexpected RuntimeError during GET /clients/" in caplog.text
