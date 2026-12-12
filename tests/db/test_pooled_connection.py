"""`pooled_connection` is the one place that decides which database errors are an outage (D-058)."""

import psycopg
import pytest

from search_api.db.pool import make_pool, pooled_connection
from search_api.domain.errors import DatabaseUnavailable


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
