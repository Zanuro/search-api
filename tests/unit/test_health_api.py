"""/health reports database connectivity (PRD 001): 200 when reachable, 503 problem when not."""

import httpx

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.clients.service import ClientService
from search_api.domain.errors import DatabaseUnavailable
from search_api.web.app import create_app


class DownDatabaseProbe:
    """Fake for a database that cannot be reached."""

    async def check(self) -> None:
        raise DatabaseUnavailable


async def test_health_is_ok_when_the_database_answers(api):
    response = await api.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_health_is_a_503_problem_when_the_database_is_down():
    app = create_app(ClientService(InMemoryClientRepository()), DownDatabaseProbe())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        response = await api.get("/health")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == "The database is unavailable. Try again shortly."
