"""Async psycopg connection pool (D-013) and the one way adapters borrow a connection from it."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import psycopg
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from search_api.domain.errors import DatabaseUnavailable

# A process keeps 50 requests in flight (D-051): ten on connections, the rest waiting for one.
# A search borrows up to three connections at once (D-066), so 50 searches need 150 borrowers.
MAX_CONNECTIONS = 10
MAX_WAITING = 140


def make_pool(database_url: str, timeout_s: float = 5.0) -> AsyncConnectionPool:
    """An unopened pool. Open it with `async with pool:` (the app lifespan does this).

    Opening does not wait for the database, so the API starts even while Postgres is down and
    answers 503 until it is reachable. `timeout_s` bounds how long a request waits for a
    connection.
    """
    return AsyncConnectionPool(
        database_url,
        open=False,
        check=AsyncConnectionPool.check_connection,
        min_size=1,
        max_size=MAX_CONNECTIONS,
        max_waiting=MAX_WAITING,
        timeout=timeout_s,
    )


@asynccontextmanager
async def pooled_connection(pool: AsyncConnectionPool) -> AsyncGenerator[AsyncConnection]:
    """A pooled connection (committed on success, rolled back on error).

    The one place that decides which database errors are an outage (D-058): a lost or
    unobtainable connection (`OperationalError`, including `PoolTimeout`, `TooManyRequests`,
    a terminated backend or a cancelled statement) becomes `DatabaseUnavailable` → 503. Every
    other `psycopg.Error` (bad SQL, missing schema, rejected data) propagates unchanged to the
    generic 500 handler, because retrying will not fix it.
    """
    try:
        async with pool.connection() as conn:
            yield conn
    except psycopg.OperationalError as exc:  # includes PoolTimeout and TooManyRequests
        raise DatabaseUnavailable from exc
