import httpx
import pytest

from search_api.db.pool import make_pool
from search_api.factory import create_app_from_env


@pytest.mark.parametrize(
    "field", ["first_name", "last_name", "description", "social_links", "title", "content"]
)
async def test_nul_rejected_before_storage_and_next_request_works(api, field):
    customer = {"first_name": "Demo", "last_name": "Tester", "email": "demo@example.org"}
    path = "/clients"
    data: dict[str, object] = dict(customer)
    if field in ("title", "content"):
        owner = (await api.post(path, json=customer)).json()
        path = f"/clients/{owner['id']}/documents"
        data = {"title": "Memo", "content": "Demo"}
    data[field] = ["https://example.org/a\0b"] if field == "social_links" else "private\0value"
    response = await api.post(path, json=data)
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"].split(".")[0] == field
    assert "private" not in response.text
    if path == "/clients":
        assert (await api.post(path, json=customer)).status_code == 201
    else:
        assert (await api.get(path)).json() == []
    assert (await api.get("/health")).status_code == 200


@pytest.mark.parametrize("keyed", [True, False])
@pytest.mark.parametrize("streaming", [True, False])
async def test_limits_count_actual_bytes_and_check_auth_first(monkeypatch, keyed, streaming):
    monkeypatch.setenv("SEARCH_API_API_KEYS", "demo-key" if keyed else "")
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    app = create_app_from_env()

    async def chunks():
        for _ in range(17):
            yield b" " * 65536

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        headers = {"content-type": "application/json"}
        if keyed:
            assert (
                await api.post("/clients", headers=headers, content=chunks())
            ).status_code == 401
            headers["X-API-Key"] = "demo-key"
        body = chunks() if streaming else b"a" * 1_048_577
        r = await api.post("/clients", headers=headers, content=body)
        assert r.status_code == 413
        assert r.headers["content-type"] == "application/problem+json"
        assert r.json()["status"] == 413
        assert (await api.get("/health")).status_code == 200


async def test_pool_has_finite_wait_queue():
    pool = make_pool("postgresql://localhost/test")
    # 0 would mean unlimited; 140 borrowers are 50 searches of three connections (D-066).
    assert 0 < pool.max_waiting <= 150


@pytest.mark.parametrize("raw", [b'{"email":', b'{"first_name":"\\ud800"}', b"\xff"])
async def test_malformed_client_cannot_break_next_request(api, raw):
    response = await api.post("/clients", headers={"content-type": "application/json"}, content=raw)
    assert response.status_code in {400, 422}
    assert response.json()["status"] == response.status_code
    assert (await api.get("/health")).status_code == 200


async def test_busy_pool_rejects_excess_request_and_recovers():
    from unittest.mock import MagicMock

    from psycopg_pool import TooManyRequests

    from search_api.db.pool import pooled_connection
    from search_api.domain.errors import DatabaseUnavailable

    pool = MagicMock()
    pool.connection.side_effect = [TooManyRequests("private"), MagicMock()]
    with pytest.raises(DatabaseUnavailable):
        async with pooled_connection(pool):
            pytest.fail("must not serve requests without a connection")
    async with pooled_connection(pool) as conn:
        assert conn is not None
