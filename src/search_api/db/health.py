"""Port for the database check behind `/health`. Adapters: Postgres and in-memory (fakes mode)."""

from typing import Protocol

from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection


class DatabaseProbe(Protocol):
    async def check(self) -> None:
        """Return if the database answers; raise DatabaseUnavailable if it does not."""
        ...


class PostgresDatabaseProbe:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def check(self) -> None:
        async with pooled_connection(self._pool) as conn:
            await conn.execute("SELECT 1")


class InMemoryDatabaseProbe:
    """Fakes mode (`SEARCH_API_USE_FAKES`): the in-memory store is always reachable."""

    async def check(self) -> None:
        return None
