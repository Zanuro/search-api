"""The Postgres database probe behind /health, against real Postgres."""

import pytest

from search_api.db.health import PostgresDatabaseProbe
from search_api.db.pool import make_pool
from search_api.domain.errors import DatabaseUnavailable


async def test_reachable_database_passes_the_check(database_url):
    async with make_pool(database_url) as pool:
        await PostgresDatabaseProbe(pool).check()


async def test_unreachable_database_raises_database_unavailable():
    async with make_pool("postgresql://search:search@127.0.0.1:1/search", timeout_s=0.5) as pool:
        with pytest.raises(DatabaseUnavailable):
            await PostgresDatabaseProbe(pool).check()
