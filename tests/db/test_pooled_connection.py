"""`pooled_connection` is the one place that decides which database errors are an outage (D-058)."""

import httpx
import psycopg
import pytest

from search_api.db.health import PostgresDatabaseProbe
from search_api.db.pool import make_pool, pooled_connection
from search_api.domain.errors import DatabaseUnavailable
from tests.unit.wiring import make_app


async def test_connection_lost_mid_query_is_database_unavailable(database_url):
    async with make_pool(database_url) as pool:
        with pytest.raises(DatabaseUnavailable) as raised:
            async with pooled_connection(pool) as conn:
                await conn.execute("SELECT pg_terminate_backend(pg_backend_pid())")
        assert isinstance(raised.value.__cause__, psycopg.OperationalError)
        async with pooled_connection(pool) as conn:  # the pool replaces the dead connection
            assert await (await conn.execute("SELECT 1")).fetchone() == (1,)


@pytest.mark.parametrize(
    ("sql", "error"),
    [
        ("SELECT 1 / 0", psycopg.errors.DivisionByZero),
        ("SELECT 'not-a-uuid'::uuid", psycopg.errors.InvalidTextRepresentation),
        ("SELECT * FROM no_such_table", psycopg.errors.UndefinedTable),
    ],
    ids=["data", "cast", "schema"],
)
async def test_query_errors_are_not_database_unavailable(database_url, sql, error):
    async with make_pool(database_url) as pool:
        with pytest.raises(error):
            async with pooled_connection(pool) as conn:
                await conn.execute(sql)


async def test_first_health_request_after_idle_disconnect_recovers(database_url):
    async with make_pool(database_url, timeout_s=2) as pool:
        async with pooled_connection(pool) as conn:
            pid = conn.info.backend_pid
        async with await psycopg.AsyncConnection.connect(database_url, autocommit=True) as admin:
            result = await admin.execute("SELECT pg_terminate_backend(%s, 1000)", (pid,))
            assert await result.fetchone() == (True,)
        app = make_app(database_probe=PostgresDatabaseProbe(pool))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            response = await api.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "database": "ok"}
