"""`make eval`: score the golden queries against a fresh database and write the report pair.

Migrates the database, seeds `evals/datasets/search_golden.json` through the API (in process, real
Postgres adapters), runs every golden query through `GET /search` and writes
`docs/evals/<date>-search.md` + `.json`. Refuses a database that already holds golden clients.
Use `python -m evals --help` for dataset, output and tag options.
"""

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path
from typing import Final

import httpx
import psycopg
from pydantic import SecretStr, ValidationError

from evals.golden import EvalDataset, EvalError, load_eval_dataset
from evals.metrics import QueryResult
from evals.report import EvalReport, build_report, write_report
from evals.runner import run_eval
from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.domain.errors import DatabaseUnavailable
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET, api_headers

DEFAULT_OUT_DIR: Final = Path("docs/evals")
DEFAULT_LABEL: Final = "current ranking"
# Leave room for generated tokens on rate-limited accounts. Only the optional
# comparison waits between fixtures. The API still makes one bounded attempt.
TAG_UPLOAD_DELAY_S: Final = 6.0


async def _pace_tag_uploads(request: httpx.Request) -> None:
    if request.method == "POST" and request.url.path.endswith("/documents"):
        await asyncio.sleep(TAG_UPLOAD_DELAY_S)


def _eval_settings(database_url: str, with_tags: bool) -> Settings:
    url = SecretStr(database_url)
    try:
        if not with_tags:
            return Settings(
                database_url=url, local_qwen=False, use_fakes=False, groq_api_key=SecretStr("")
            )
        settings = Settings(database_url=url, local_qwen=False, use_fakes=False)
    except ValidationError as exc:
        fields = ", ".join(f"SEARCH_API_{str(e['loc'][0]).upper()}" for e in exc.errors())
        raise EvalError(f"invalid configuration. Check {fields}.") from exc
    if not settings.groq_api_key:
        raise EvalError("--with-tags requires SEARCH_API_GROQ_API_KEY")
    return settings


async def evaluate(
    database_url: str, dataset: EvalDataset, *, with_tags: bool = False, keyword_only: bool = False
) -> list[QueryResult]:
    """Migrate, then seed and query through the app over `database_url` (real adapters)."""
    settings = _eval_settings(database_url, with_tags)
    await migrate(database_url, discover_migrations(MIGRATIONS_DIR))
    app = build_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=transport,
            base_url="http://eval",
            headers=api_headers(settings.api_keys),
            event_hooks={"request": [_pace_tag_uploads]} if with_tags else None,
        ) as api,
    ):
        return await run_eval(api, dataset, with_tags=with_tags, keyword_only=keyword_only)


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        dataset = load_eval_dataset(args.dataset)  # sync file read, outside the event loop
        results = asyncio.run(
            evaluate(
                args.database_url, dataset, with_tags=args.with_tags, keyword_only=args.keyword_only
            )
        )
        report = build_report(
            results,
            day=today or date.today(),
            label=args.label + (" (keyword only)" if args.keyword_only else ""),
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
    parser.add_argument(
        "--with-tags",
        action="store_true",
        help="send document content to Groq and require tags on every upload",
    )
    parser.add_argument(
        "--keyword-only", action="store_true", help="skip semantic retrieval during search"
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--label", default=DEFAULT_LABEL, help="what this run measures")
    return parser


def _fail(reason: str) -> int:
    print(f"eval failed: {reason}", file=sys.stderr)
    return 1


def _summary(report: EvalReport, paths: tuple[Path, Path]) -> str:
    lines = [
        f"{target.label}: n/a (no eligible queries)"
        if target.actual is None
        else f"{target.label}: {target.actual:.2f} "
        f"(target ≥ {target.minimum:.2f}) {'met' if target.met else 'NOT met'}"
        for target in report.targets
    ]
    summary = report.summary
    lines.append(f"{summary.queries_passed}/{summary.queries} queries pass")
    lines += [f"wrote {path}" for path in paths]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
