"""`make eval` end to end over real Postgres: migrate, seed the golden data through the API, run
every golden query through the real search adapters, write the dated report pair."""

import asyncio
from datetime import date

from psycopg import AsyncConnection

from search_api.evals.__main__ import main
from search_api.evals.report import EvalReport

DAY = date(2026, 12, 12)


async def _main(argv: list[str]) -> int:
    # main() runs its own event loop (asyncio.run), so it gets a thread of its own here.
    return await asyncio.to_thread(main, argv, DAY)


async def test_writes_both_report_files_for_the_whole_golden_set(
    empty_database, tmp_path, capsys, monkeypatch
):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "invalid token")
    monkeypatch.setenv("SEARCH_API_API_KEYS", "eval-example")
    code = await _main(
        ["--database-url", empty_database, "--out-dir", str(tmp_path), "--label", "t"]
    )

    assert code == 0
    report = EvalReport.model_validate_json((tmp_path / "2026-12-12-search.json").read_text())
    assert len(report.results) == 18
    brief = next(result for result in report.results if result.id == "brief-client")
    assert brief.passed
    assert brief.top[0] == "john_doe"
    markdown = (tmp_path / "2026-12-12-search.md").read_text()
    assert markdown.startswith("# Search eval — 2026-12-12 — t")
    output = capsys.readouterr().out
    assert "2026-12-12-search.md" in output
    assert "0/18 documents with LLM tags" in output


async def test_a_database_that_is_not_empty_is_refused(empty_database, tmp_path, capsys):
    argv = ["--database-url", empty_database, "--out-dir", str(tmp_path)]
    assert await _main(argv) == 0

    code = await _main([*argv, "--out-dir", str(tmp_path / "second")])

    assert code == 1
    assert "database not empty" in capsys.readouterr().err
    assert not (tmp_path / "second").exists()


async def test_an_unreachable_database_fails_with_a_labelled_message(tmp_path, capsys):
    url = "postgresql://search:search@127.0.0.1:1/none?connect_timeout=2"

    code = await _main(["--database-url", url, "--out-dir", str(tmp_path)])

    assert code == 1
    assert "eval failed: database unreachable" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


async def test_a_failing_migration_fails_with_a_labelled_message(empty_database, tmp_path, capsys):
    async with await AsyncConnection.connect(empty_database, autocommit=True) as conn:
        await conn.execute("CREATE TABLE clients (id int)")  # migration 0001 creates `clients`

    code = await _main(["--database-url", empty_database, "--out-dir", str(tmp_path)])

    assert code == 1
    assert "eval failed: database error: " in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []
