"""Each reviewer key gets a request budget, so a leaked key cannot drain the free tiers (D-069)."""

import logging

import httpx
import psycopg
import pytest
from pydantic import SecretStr

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.errors import DatabaseUnavailable
from search_api.factory import create_app_from_env
from search_api.rate_limit import RateLimiter
from search_api.web.rate_limit import KeyRateLimit
from tests.unit.wiring import make_app

KEY = "first-example"
OTHER_KEY = "second-example"
ADA = {"first_name": "Ada", "last_name": "Lee", "email": "ada@example.com"}
PERIOD = {60: "read budget for this minute", 3600: "write budget for this hour"}


@pytest.fixture
async def limited(monkeypatch):
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    monkeypatch.setenv("SEARCH_API_API_KEYS", f"{KEY}, {OTHER_KEY}")
    monkeypatch.setenv("SEARCH_API_READS_PER_MINUTE", "2")
    monkeypatch.setenv("SEARCH_API_WRITES_PER_HOUR", "1")
    transport = httpx.ASGITransport(app=create_app_from_env())
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", headers={"X-API-Key": KEY}
    ) as api:
        yield api


def _assert_rate_limited(response: httpx.Response, window_s: int) -> None:
    assert response.status_code == 429
    assert response.headers["Content-Type"] == "application/problem+json"
    retry_after = int(response.headers["Retry-After"])
    assert 1 <= retry_after <= window_s
    # The playground shows `detail`, not headers, so the wait is spelled out there too.
    assert response.json() == {
        "type": "about:blank",
        "title": "Too many requests",
        "status": 429,
        "detail": f"This API key has used its {PERIOD[window_s]}. Retry in {retry_after} s.",
    }


async def test_reads_over_the_per_minute_limit_get_429_with_retry_after(limited):
    assert [(await limited.get("/search", params={"q": "ada"})).status_code for _ in range(2)] == [
        200,
        200,
    ]

    _assert_rate_limited(await limited.get("/clients/unknown"), 60)


async def test_writes_over_the_per_hour_limit_get_429_and_store_nothing(limited):
    assert (await limited.post("/clients", json=ADA)).status_code == 201

    second = ADA | {"email": "ada.two@example.com"}
    _assert_rate_limited(await limited.post("/clients", json=second), 3600)
    hits = (await limited.get("/search", params={"q": "ada"})).json()
    assert [hit["client"]["email"] for hit in hits] == [ADA["email"]]


async def test_reads_and_writes_have_separate_budgets(limited):
    assert (await limited.post("/clients", json=ADA)).status_code == 201
    assert (await limited.get("/search", params={"q": "ada"})).status_code == 200


async def test_a_second_key_keeps_its_own_budget(limited):
    for _ in range(3):
        await limited.get("/search", params={"q": "ada"})

    other = await limited.get("/search", params={"q": "ada"}, headers={"X-API-Key": OTHER_KEY})
    assert other.status_code == 200


async def test_the_429_and_its_log_carry_no_key_material(limited, caplog):
    caplog.set_level(logging.DEBUG)
    for _ in range(3):
        response = await limited.get("/search", params={"q": "ada"})

    assert response.status_code == 429
    assert "rate limit" in caplog.text
    for secret in (KEY, OTHER_KEY):
        assert secret not in response.text + str(response.headers) + caplog.text
    assert not any(len(word) == 64 for word in caplog.text.split())  # no SHA-256 fingerprint


async def test_public_paths_are_not_counted(limited):
    for _ in range(5):
        assert (await limited.get("/health")).status_code == 200
    assert (await limited.get("/search", params={"q": "ada"})).status_code == 200


async def test_keyless_local_mode_has_no_limit(monkeypatch):
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    monkeypatch.setenv("SEARCH_API_READS_PER_MINUTE", "1")
    transport = httpx.ASGITransport(app=create_app_from_env())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        statuses = {(await api.get("/search", params={"q": "ada"})).status_code for _ in range(5)}
    assert statuses == {200}


class BrokenRequestCounter:
    """Fake for a counter store that fails: lost connection, or a schema that is not migrated."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    async def hit(self, key, bucket, window_start) -> int:
        raise self.error


@pytest.fixture
def clients() -> InMemoryClientRepository:
    return InMemoryClientRepository()


def _broken_api(clients: InMemoryClientRepository, error: Exception) -> httpx.AsyncClient:
    limiter = RateLimiter(BrokenRequestCounter(error), 60, 30)
    app = make_app(clients, api_keys=(SecretStr(KEY),), rate_limiter=limiter)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_a_lost_counter_connection_is_a_503_and_the_route_never_runs(clients, caplog):
    lost = DatabaseUnavailable()
    lost.__cause__ = psycopg.OperationalError("server closed the connection")
    async with _broken_api(clients, lost) as api:
        response = await api.post("/clients", json=ADA, headers={"X-API-Key": KEY})

    assert response.status_code == 503
    assert response.json()["detail"] == "The database is unavailable. Try again shortly."
    assert clients.list_all() == []
    assert "rate limit check: OperationalError" in caplog.text


async def test_a_broken_counter_table_is_a_500_and_the_route_never_runs(clients):
    missing = psycopg.errors.UndefinedTable('relation "rate_limit_windows" does not exist')
    async with _broken_api(clients, missing) as api:
        response = await api.post("/clients", json=ADA, headers={"X-API-Key": KEY})

    assert response.status_code == 500
    assert response.json()["title"] == "Internal server error"
    assert clients.list_all() == []


async def test_a_broken_counter_never_turns_a_bad_key_into_access(clients):
    async with _broken_api(clients, DatabaseUnavailable()) as api:
        response = await api.post("/clients", json=ADA, headers={"X-API-Key": "wrong-example"})

    assert response.status_code == 401


async def test_lifespan_events_pass_through_uncounted():
    reached = []

    async def app(scope, receive, send):
        reached.append(scope["type"])

    async def unused(*_):
        raise AssertionError("the rate limit answered a lifespan event itself")

    limiter = RateLimiter(BrokenRequestCounter(AssertionError("counted")), 60, 30)
    await KeyRateLimit(app, limiter)({"type": "lifespan", "state": {}}, unused, unused)
    assert reached == ["lifespan"]
