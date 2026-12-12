"""One throwaway database per model and dataset, migrated with the model's vector size.

The production schema stores `vector(384)` (`migrations/0007_document_chunks.sql`). The benchmark
rewrites that one column type in memory for a model of another size; the files never change.
"""

from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from evals.golden import EvalError
from search_api.db.migrations import MIGRATIONS_DIR, Migration, discover_migrations, migrate
from search_api.domain.errors import DatabaseUnavailable

PRODUCTION_COLUMN = "vector(384)"
# pgvector's HNSW index type accepts vectors of up to 2000 dimensions.
HNSW_MAX_DIMENSIONS = 2000
CONNECT_TIMEOUT_S = 10


def with_dimension(migrations: Sequence[Migration], dimension: int) -> list[Migration]:
    """The migrations with the chunk embedding column resized to `dimension`."""
    if dimension > HNSW_MAX_DIMENSIONS:
        raise EvalError(f"HNSW indexes at most {HNSW_MAX_DIMENSIONS} dimensions, not {dimension}")
    found = sum(migration.sql.count(PRODUCTION_COLUMN) for migration in migrations)
    if found != 1:
        raise EvalError(f"expected one {PRODUCTION_COLUMN} column in the migrations, found {found}")
    column = f"vector({dimension})"
    return [Migration(m.version, m.sql.replace(PRODUCTION_COLUMN, column)) for m in migrations]


@asynccontextmanager
async def fresh_database(admin_url: str, name: str, dimension: int) -> AsyncGenerator[str]:
    """Create `name` next to the admin database, migrate it for `dimension`, drop it afterwards.

    Yields its connection string. `name` comes from the benchmark, never from user input, and is
    quoted as an identifier anyway.
    """
    await _admin(admin_url, sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)"), name)
    await _admin(admin_url, sql.SQL("CREATE DATABASE {}"), name)
    url = make_conninfo(admin_url, dbname=name)
    try:
        await migrate(url, with_dimension(discover_migrations(MIGRATIONS_DIR), dimension))
        yield url
    finally:
        await _admin(admin_url, sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)"), name)


async def _admin(admin_url: str, statement: sql.SQL, name: str) -> None:
    try:
        conn = await psycopg.AsyncConnection.connect(
            admin_url, autocommit=True, connect_timeout=CONNECT_TIMEOUT_S
        )
    except psycopg.OperationalError as exc:
        raise DatabaseUnavailable from exc
    async with conn:
        await conn.execute(statement.format(sql.Identifier(name)))
