"""Database and integration lanes: real pgvector Postgres in a throwaway container.

Every test starts from an empty `public` schema, so tests never see each other's rows.
"""

import os
from collections.abc import AsyncIterator

import pytest
from psycopg import AsyncConnection

TEST_DATABASE_URL_ENV = "SEARCH_API_TEST_DATABASE_URL"


@pytest.fixture
def database_url() -> str:
    url = os.environ.get(TEST_DATABASE_URL_ENV)
    if not url:
        pytest.skip(f"{TEST_DATABASE_URL_ENV} not set — run `make test-db`")
    return url


@pytest.fixture
async def empty_database(database_url: str) -> AsyncIterator[str]:
    """An empty `public` schema (extensions and tables dropped). Yields the URL."""
    async with await AsyncConnection.connect(database_url, autocommit=True) as conn:
        await conn.execute("DROP SCHEMA public CASCADE")
        await conn.execute("CREATE SCHEMA public")
    yield database_url


@pytest.fixture(autouse=True)
def isolate_api_keys(monkeypatch):
    """Keep local reviewer credentials out of every test app."""
    monkeypatch.setenv("SEARCH_API_API_KEYS", "")
    monkeypatch.setenv("SEARCH_API_LOCAL_QWEN", "false")
