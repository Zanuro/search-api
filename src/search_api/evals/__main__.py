"""`make eval`: score the golden queries against a fresh database and write the report pair.

Migrates the database, seeds `evals/datasets/search_golden.json` through the API (in process, real
Postgres adapters), runs every golden query through `GET /search` and writes
`docs/evals/<date>-search.md` + `.json`. Refuses a database that already holds golden clients.
Run: `python -m search_api.evals --database-url URL [--dataset PATH] [--out-dir DIR] [--label L]`.
"""

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path
from typing import Final

import httpx
import psycopg
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.domain.errors import DatabaseUnavailable
from search_api.evals.golden import EvalDataset, EvalError, load_eval_dataset
from search_api.evals.metrics import QueryResult
from search_api.evals.report import EvalReport, build_report, write_report
from search_api.evals.runner import run_eval
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET

DEFAULT_OUT_DIR: Final = Path("docs/evals")
DEFAULT_LABEL: Final = "current ranking"


async def evaluate(database_url: str, dataset: EvalDataset) -> list[QueryResult]:
    """Migrate, then seed and query through the app over `database_url` (real adapters)."""
    await migrate(database_url, discover_migrations(MIGRATIONS_DIR))
    app = build_app(
        Settings(database_url=SecretStr(database_url), use_fakes=False, groq_api_key=SecretStr(""))
    )
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://eval") as api,
    ):
        return await run_eval(api, dataset)


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        dataset = load_eval_dataset(args.dataset)  # sync file read, outside the event loop
        results = asyncio.run(evaluate(args.database_url, dataset))
        report = build_report(
            results,
            day=today or date.today(),
            label=args.label,
            dataset=args.dataset,
            version=dataset.version,
        )
        paths = write_report(report, args.out_dir)
    except EvalError as exc:
        return _fail(str(exc))
    except DatabaseUnavailable:
        return _fail("database unreachable — check --database-url (make eval starts one)")
    except psycopg.Error as exc:
        # Primary message + SQLSTATE only: a DETAIL line can quote row values (customer data).
        return _fail(f"database error: {exc.diag.message_primary} (SQLSTATE {exc.sqlstate})")
    print(_summary(report, paths))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--database-url", required=True, help="an empty, throwaway database")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--label", default=DEFAULT_LABEL, help="what this run measures")
    return parser


def _fail(reason: str) -> int:
    print(f"eval failed: {reason}", file=sys.stderr)
    return 1


def _summary(report: EvalReport, paths: tuple[Path, Path]) -> str:
    lines = [
        f"{target.label}: {'n/a' if target.actual is None else f'{target.actual:.2f}'} "
        f"(target ≥ {target.minimum:.2f}) {'met' if target.met else 'NOT met'}"
        for target in report.targets
    ]
    summary = report.summary
    lines.append(f"{summary.queries_passed}/{summary.queries} queries pass")
    lines += [f"wrote {path}" for path in paths]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
