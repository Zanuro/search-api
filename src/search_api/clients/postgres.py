"""Postgres client repository: parameterised SQL over the async pool (D-013)."""

from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.domain.clients import Client
from search_api.domain.errors import DuplicateEmail

EMAIL_UNIQUE_INDEX = "clients_email_lower_key"  # migrations/0002_clients_email_unique.sql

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
        try:
            async with pooled_connection(self._pool) as conn:
                await conn.execute(_INSERT, client.model_dump())
        except psycopg.errors.UniqueViolation as exc:
            if exc.diag.constraint_name != EMAIL_UNIQUE_INDEX:
                raise
            raise DuplicateEmail from exc

    async def delete(self, client_id: UUID) -> bool:
        async with pooled_connection(self._pool) as conn:
            result = await conn.execute("DELETE FROM clients WHERE id = %s", (client_id,))
            return result.rowcount == 1

    async def get(self, client_id: UUID) -> Client | None:
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            row = await (await cursor.execute(_SELECT_BY_ID, (client_id,))).fetchone()
        return None if row is None else Client.model_validate(row)
