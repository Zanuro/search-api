"""The Fake's trigram similarity (`search/trigram.py`) equals Postgres `pg_trgm.similarity()`."""

import pytest
from psycopg import AsyncConnection

from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.search.trigram import similarity
from tests.unit.test_search_trigram import PG_TRGM_SIMILARITY

PAIRS = [(a, b) for a, b, _ in PG_TRGM_SIMILARITY] + [
    ("doe jon", "john doe"),
    ("JON DOE", "john doe"),
    ("tanaka-family-office", "a tanaka tanaka family office jp"),
    ("%_.", "john doe"),
]


@pytest.mark.parametrize(("a", "b"), PAIRS)
async def test_python_similarity_equals_pg_trgm(empty_database: str, a: str, b: str):
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    async with await AsyncConnection.connect(empty_database) as conn:
        row = await (await conn.execute("SELECT similarity(%s, %s)", (a, b))).fetchone()

    assert row is not None
    assert similarity(a, b) == pytest.approx(row[0], abs=1e-6)
