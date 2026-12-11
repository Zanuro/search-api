"""Async psycopg connection pool (D-013)."""

from psycopg_pool import AsyncConnectionPool


def make_pool(database_url: str, timeout_s: float = 5.0) -> AsyncConnectionPool:
    """An unopened pool. Open it with `async with pool:` (the app lifespan does this).

    Opening does not wait for the database, so the API starts even while Postgres is down and
    answers 503 until it is reachable. `timeout_s` bounds how long a request waits for a
    connection.
    """
    return AsyncConnectionPool(database_url, open=False, min_size=1, max_size=10, timeout=timeout_s)
