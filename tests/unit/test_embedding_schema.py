"""The benchmark stores each model's own vector size in its throwaway database; the production
migrations on disk stay `vector(384)`."""

import pytest

from evals.embeddings.database import with_dimension
from evals.golden import EvalError
from search_api.db.migrations import MIGRATIONS_DIR, Migration, discover_migrations


def test_the_chunk_column_takes_the_model_dimension_in_memory_only():
    migrations = discover_migrations(MIGRATIONS_DIR)

    changed = with_dimension(migrations, 768)

    assert [m.version for m in changed] == [m.version for m in migrations]
    assert sum("vector(768)" in m.sql for m in changed) == 1
    assert not [m for m in changed if "vector(384)" in m.sql]
    assert sum("vector(384)" in m.sql for m in discover_migrations(MIGRATIONS_DIR)) == 1


@pytest.mark.parametrize(
    ("sql", "dimension", "reason"),
    [
        ("CREATE TABLE t (e vector(512));", 768, "found 0"),
        ("a vector(384); b vector(384);", 768, "found 2"),
        ("a vector(384);", 2001, "HNSW indexes at most 2000"),
    ],
)
def test_an_override_that_cannot_be_applied_safely_is_refused(sql, dimension, reason):
    with pytest.raises(EvalError, match=reason):
        with_dimension([Migration(version="0001_x", sql=sql)], dimension)
