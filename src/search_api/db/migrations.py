"""Plain-SQL migration runner (D-013).

`migrations/NNNN_name.sql` files are applied in version order, each in its own transaction, and
recorded in `schema_migrations`; already-recorded versions are skipped, so re-running is safe.
Run it with `make migrate` (`python -m search_api.db.migrations`); the compose `api` service runs
it on start.
"""

import asyncio
import logging
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import psycopg
from psycopg import AsyncConnection

from search_api.config import Settings, load_settings
from search_api.domain.errors import DatabaseUnavailable

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "migrations"
MIGRATION_FILE = re.compile(r"^\d{4}_[a-z0-9_]+\.sql$")
CONNECT_TIMEOUT_S = 10

_CREATE_LEDGER = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


@dataclass(frozen=True)
class Migration:
    version: str
    sql: str


def discover_migrations(directory: Path) -> list[Migration]:
    """Every `NNNN_name.sql` file in `directory`, in version order; other files are ignored."""
    files = sorted(path for path in directory.iterdir() if MIGRATION_FILE.match(path.name))
    return [Migration(version=path.stem, sql=path.read_text()) for path in files]


async def apply_migrations(conn: AsyncConnection, migrations: Sequence[Migration]) -> list[str]:
    """Apply the not-yet-recorded migrations in order. Returns the versions applied now.

    A failing migration is rolled back (it and its ledger row) and its error propagates; the
    migrations before it stay applied.
    """
    await conn.execute(_CREATE_LEDGER)
    rows = await (await conn.execute("SELECT version FROM schema_migrations")).fetchall()
    await conn.commit()
    already_applied = {row[0] for row in rows}

    applied_now: list[str] = []
    for migration in migrations:
        if migration.version in already_applied:
            continue
        async with conn.transaction():
            # Multiple statements are allowed because no parameters are passed.
            await conn.execute(migration.sql.encode())
            await conn.execute(
                "INSERT INTO schema_migrations (version) VALUES (%s)", (migration.version,)
            )
        applied_now.append(migration.version)
    return applied_now


async def migrate(database_url: str, migrations: Sequence[Migration]) -> list[str]:
    """Connect and apply `migrations`. Raises DatabaseUnavailable if Postgres can't be reached."""
    try:
        conn = await AsyncConnection.connect(database_url, connect_timeout=CONNECT_TIMEOUT_S)
    except psycopg.OperationalError as exc:
        raise DatabaseUnavailable from exc
    async with conn:
        return await apply_migrations(conn, migrations)


def main(settings: Settings | None = None, directory: Path = MIGRATIONS_DIR) -> int:
    """CLI entry point. Returns the process exit code; failures get a labelled log line."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = settings or load_settings()
    migrations = discover_migrations(directory)
    try:
        applied = asyncio.run(migrate(settings.database_url.get_secret_value(), migrations))
    except DatabaseUnavailable:
        logger.error(
            "migrate: database unreachable — check SEARCH_API_DATABASE_URL and that Postgres "
            "is running (make db-up)"
        )
        return 1
    except psycopg.Error as exc:
        # The primary message and SQLSTATE only: Postgres's DETAIL line can quote row values
        # (e.g. the duplicated email when a unique index fails), which is customer data.
        logger.error(
            "migrate: a migration failed and was rolled back: %s (SQLSTATE %s)",
            exc.diag.message_primary,
            exc.sqlstate,
        )
        return 1
    logger.info("migrate: %d applied %s, schema up to date", len(applied), applied)
    return 0


if __name__ == "__main__":
    sys.exit(main())
