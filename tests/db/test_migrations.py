"""The SQL migration runner against real Postgres."""

import logging
from pathlib import Path
from typing import LiteralString

import pytest
from psycopg import AsyncConnection
from psycopg.errors import UndefinedColumn
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import (
    MIGRATIONS_DIR,
    Migration,
    apply_migrations,
    discover_migrations,
    main,
)
from search_api.summaries.extractive import ExtractiveSummarizer


async def _scalar_list(url: str, sql: LiteralString) -> list[str]:
    async with await AsyncConnection.connect(url) as conn:
        rows = await (await conn.execute(sql)).fetchall()
    return [row[0] for row in rows]


async def test_project_migrations_create_extensions_and_tables(empty_database):
    async with await AsyncConnection.connect(empty_database) as conn:
        applied = await apply_migrations(conn, discover_migrations(MIGRATIONS_DIR))

    assert applied[0] == "0001_init"
    extensions = await _scalar_list(empty_database, "SELECT extname FROM pg_extension")
    assert {"vector", "pg_trgm", "unaccent"} <= set(extensions)
    tables = await _scalar_list(
        empty_database, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    )
    assert {"clients", "documents", "schema_migrations"} <= set(tables)


async def test_migrations_apply_in_version_order_and_are_recorded(empty_database, tmp_path: Path):
    # 0002 depends on 0001's table: applying out of order would fail.
    (tmp_path / "0002_add_note.sql").write_text("ALTER TABLE t ADD COLUMN note text;")
    (tmp_path / "0001_create_t.sql").write_text("CREATE TABLE t (id int);")
    (tmp_path / "README.md").write_text("not a migration")

    async with await AsyncConnection.connect(empty_database) as conn:
        applied = await apply_migrations(conn, discover_migrations(tmp_path))

    assert applied == ["0001_create_t", "0002_add_note"]
    recorded = await _scalar_list(
        empty_database, "SELECT version FROM schema_migrations ORDER BY version"
    )
    assert recorded == ["0001_create_t", "0002_add_note"]


async def test_rerunning_migrations_applies_nothing_and_keeps_data(empty_database):
    migrations = discover_migrations(MIGRATIONS_DIR)
    async with await AsyncConnection.connect(empty_database) as conn:
        await apply_migrations(conn, migrations)
        await conn.execute(
            "INSERT INTO clients (id, first_name, last_name, email, created_at)"
            " VALUES (gen_random_uuid(), 'John', 'Doe', 'john@x.com', now())"
        )
        await conn.commit()

        second_run = await apply_migrations(conn, migrations)

    assert second_run == []
    assert await _scalar_list(empty_database, "SELECT email FROM clients") == ["john@x.com"]


async def test_a_failing_migration_is_rolled_back_and_not_recorded(empty_database):
    broken = [
        Migration(version="0001_ok", sql="CREATE TABLE ok (id int);"),
        Migration(version="0002_broken", sql="CREATE TABLE half (id int); SELECT nope;"),
    ]

    async with await AsyncConnection.connect(empty_database) as conn:
        with pytest.raises(UndefinedColumn, match="nope"):
            await apply_migrations(conn, broken)

    recorded = await _scalar_list(empty_database, "SELECT version FROM schema_migrations")
    assert recorded == ["0001_ok"]
    tables = await _scalar_list(
        empty_database, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    )
    assert "half" not in tables


def test_cli_reports_an_unreachable_database_with_a_labelled_message(caplog):
    settings = Settings(database_url=SecretStr("postgresql://search:s3cret@127.0.0.1:1/search"))

    exit_code = main(settings)

    assert exit_code == 1
    assert "migrate: database unreachable" in caplog.text
    assert "s3cret" not in caplog.text


def test_cli_applies_pending_migrations_and_exits_zero(empty_database, caplog):
    caplog.set_level(logging.INFO)
    exit_code = main(Settings(database_url=SecretStr(empty_database)))

    assert exit_code == 0
    assert "0001_init" in caplog.text


def test_cli_reports_a_failing_migration_and_exits_nonzero(empty_database, tmp_path, caplog):
    (tmp_path / "0001_broken.sql").write_text("SELECT nope;")

    exit_code = main(Settings(database_url=SecretStr(empty_database)), directory=tmp_path)

    assert exit_code == 1
    assert "migrate: a migration failed and was rolled back" in caplog.text


def test_cli_failure_log_names_the_error_but_not_the_rows_it_hit(empty_database, tmp_path, caplog):
    # Like 0002 on a dev volume holding duplicate emails: Postgres's DETAIL line quotes the row.
    (tmp_path / "0001_clients.sql").write_text(
        "CREATE TABLE people (email text);"
        "INSERT INTO people VALUES ('Ada@example.com'), ('ada@example.com');"
    )
    (tmp_path / "0002_unique.sql").write_text(
        "CREATE UNIQUE INDEX people_email_key ON people (lower(email));"
    )

    exit_code = main(Settings(database_url=SecretStr(empty_database)), directory=tmp_path)

    assert exit_code == 1
    assert 'could not create unique index "people_email_key"' in caplog.text
    assert "ada@example.com" not in caplog.text.lower()


async def test_existing_documents_get_the_same_lead_sentences_as_new_uploads(empty_database):
    migrations = discover_migrations(MIGRATIONS_DIR)
    contents = [
        "\nDue €1.25.   Paid? Yes! Four.",
        "Paid. " + "x" * 295,
        "漢" * 301,
        "\xa0" * 301 + "A",
    ]
    async with await AsyncConnection.connect(empty_database) as conn:
        await apply_migrations(conn, [m for m in migrations if m.version < "0008"])
        await conn.execute(
            "INSERT INTO clients (id, first_name, last_name, email, created_at)"
            " VALUES (gen_random_uuid(), 'John', 'Doe', 'john@x.com', now())"
        )
        for content in contents:
            await conn.execute(
                "INSERT INTO documents (id, client_id, title, content, created_at)"
                " SELECT gen_random_uuid(), id, 'Bill', %s, now() FROM clients",
                (content,),
            )
        await conn.commit()

        await apply_migrations(conn, migrations)
        rows = await (
            await conn.execute("SELECT content, summary, summary_source, tags FROM documents")
        ).fetchall()

    assert len(rows) == len(contents)
    for content, summary, source, tags in rows:
        expected = await ExtractiveSummarizer().summarize(content)
        assert (summary, source, tags) == (expected.summary, "extractive", [])


async def test_exact_owner_components_have_indexes(empty_database):
    async with await AsyncConnection.connect(empty_database) as conn:
        await apply_migrations(conn, discover_migrations(MIGRATIONS_DIR))
    indexes = await _scalar_list(
        empty_database, "SELECT indexname FROM pg_indexes WHERE tablename='clients'"
    )
    assert {"clients_first_fold_idx", "clients_last_fold_idx"} <= set(indexes)
