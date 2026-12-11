"""Postgres client repository: parameterised SQL over the async pool (D-013)."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.domain.clients import Client
from search_api.domain.errors import DatabaseUnavailable

_INSERT = """
INSERT INTO clients (id, first_name, last_name, email, description, social_links, created_at)
VALUES (%(id)s, %(first_name)s, %(last_name)s, %(email)s, %(description)s, %(social_links)s,
        %(created_at)s)
"""

_SELECT_BY_ID = """
SELECT id, first_name, last_name, email, description, social_links, created_at
FROM clients
WHERE id = %s
"""


class PostgresClientRepository:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def add(self, client: Client) -> None:
        async with self._connection() as conn:
            await conn.execute(_INSERT, client.model_dump())

    async def get(self, client_id: UUID) -> Client | None:
        async with self._connection() as conn:
            cursor = conn.cursor(row_factory=dict_row)
            row = await (await cursor.execute(_SELECT_BY_ID, (client_id,))).fetchone()
        return None if row is None else Client.model_validate(row)

    @asynccontextmanager
    async def _connection(self) -> AsyncGenerator[AsyncConnection]:
        """A pooled connection (committed on success); connectivity errors → DatabaseUnavailable."""
        try:
            async with self._pool.connection() as conn:
                yield conn
        except psycopg.OperationalError as exc:  # includes PoolTimeout
            raise DatabaseUnavailable from exc
