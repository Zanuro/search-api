"""Postgres document repository: parameterised SQL over the async pool (D-013)."""

from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.documents.repository import Chunks
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound
from search_api.domain.paging import DocumentPosition

CLIENT_FOREIGN_KEY = "documents_client_id_fkey"  # migrations/0003_documents.sql

_INSERT = """
INSERT INTO documents (id, client_id, title, content, created_at, summary, summary_source, tags,
                       pdf_page_starts)
VALUES (%(id)s, %(client_id)s, %(title)s, %(content)s, %(created_at)s,
        %(summary)s, %(summary_source)s, %(tags)s, %(pdf_page_starts)s)
"""

_SELECT_BY_ID = """
SELECT id, client_id, title, content, created_at, summary, summary_source, tags
FROM documents
WHERE id = %s
"""

_SELECT_FOR_CLIENT = """
SELECT id, client_id, title, content, created_at, summary, summary_source, tags
FROM documents
WHERE client_id = %s AND (created_at,id)<(coalesce(%s::timestamptz,'infinity'),%s)
ORDER BY created_at DESC, id DESC LIMIT %s
"""


async def _insert_chunks(conn: psycopg.AsyncConnection, document_id: UUID, chunks: Chunks) -> None:
    async with conn.cursor() as cursor:
        await cursor.executemany(
            "INSERT INTO document_chunks (document_id, ordinal, text, embedding) "
            "VALUES (%s, %s, %s, %s::vector)",
            [(document_id, i, text, str(vector)) for i, (text, vector) in enumerate(chunks)],
        )


class PostgresDocumentRepository:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def add(self, document: Document, chunks: Chunks = ()) -> None:
        try:
            async with pooled_connection(self._pool) as conn:
                await conn.execute(
                    _INSERT, {**document.model_dump(), "pdf_page_starts": document.pdf_page_starts}
                )
                await _insert_chunks(conn, document.id, chunks)
        except psycopg.errors.ForeignKeyViolation as exc:
            if exc.diag.constraint_name != CLIENT_FOREIGN_KEY:
                raise
            raise ClientNotFound from exc

    async def delete(self, document_id: UUID) -> bool:
        async with pooled_connection(self._pool) as conn:
            # Cancel first. If publication wins the race, the next statement sees the document.
            cancelled = await conn.execute("DELETE FROM import_jobs WHERE id=%s", (document_id,))
            if cancelled.rowcount:
                return True
            result = await conn.execute("DELETE FROM documents WHERE id = %s", (document_id,))
            return result.rowcount == 1

    async def get(self, document_id: UUID) -> Document | None:
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            row = await (await cursor.execute(_SELECT_BY_ID, (document_id,))).fetchone()
        return None if row is None else Document.model_validate(row)

    async def count(self) -> int:
        async with pooled_connection(self._pool) as conn:
            [(total,)] = await (
                await conn.execute(
                    "SELECT (SELECT count(*) FROM documents)"
                    "+(SELECT count(*) FROM import_jobs WHERE failures<3)"
                )
            ).fetchall()
        return int(total)

    async def list_for_client(
        self, client_id: UUID, limit: int = 20, after: DocumentPosition | None = None
    ) -> list[Document]:
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            stamp, key = after.key if after else (None, None)
            rows = await (
                await cursor.execute(_SELECT_FOR_CLIENT, (client_id, stamp, key, limit))
            ).fetchall()
        return [Document.model_validate(row) for row in rows]

    async def ids(self, after: UUID | None, limit: int) -> list[UUID]:
        async with pooled_connection(self._pool) as conn:
            if after is None:
                result = await conn.execute(
                    "SELECT id FROM documents ORDER BY id LIMIT %s", (limit,)
                )
            else:
                result = await conn.execute(
                    "SELECT id FROM documents WHERE id>%s ORDER BY id LIMIT %s", (after, limit)
                )
            rows = await result.fetchall()
        return [row[0] for row in rows]

    async def replace_chunks(self, document_id: UUID, chunks: Chunks) -> bool:
        async with pooled_connection(self._pool) as conn:
            # Inference happened outside this transaction. Serialize with deletes only now.
            locked = await conn.execute(
                "SELECT id FROM documents WHERE id = %s FOR UPDATE", (document_id,)
            )
            if await locked.fetchone() is None:
                return False
            await conn.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
            await _insert_chunks(conn, document_id, chunks)
            return True
