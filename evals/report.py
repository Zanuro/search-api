"""The eval report: `docs/SCOPE.md` quality targets vs the measured metrics, then every query.

Written as `<date>-search.md` (to read) and `<date>-search.json` (to diff runs) in `docs/evals/`.
"""

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, computed_field

from evals.golden import EvalError
from evals.metrics import EvalSummary, QueryResult, summarize

Metric = Literal["document_recall_at_5", "mrr", "client_top_1"]

# docs/SCOPE.md § Quality targets (keep in step with that file).
SCOPE_TARGETS: tuple[tuple[Metric, str, float], ...] = (
    ("document_recall_at_5", "Document recall@5", 0.9),
    ("mrr", "MRR", 0.7),
    ("client_top_1", "Client top-1 accuracy", 0.9),
)
# Results per query shown in the markdown table (the JSON keeps metrics.TOP_KEPT).
TOP_SHOWN = 5
NOT_AVAILABLE = "n/a"
NONE = "—"


class Target(BaseModel):
    metric: Metric
    label: str
    minimum: float
    actual: float | None

    @computed_field
    @property
    def met(self) -> bool | None:
        return None if self.actual is None else self.actual >= self.minimum


class EvalReport(BaseModel):
    day: date
    label: str
    dataset: str
    dataset_version: int
    targets: list[Target]
    summary: EvalSummary
    results: list[QueryResult]


def build_report(
    results: Sequence[QueryResult], *, day: date, label: str, dataset: Path, version: int
) -> EvalReport:
    summary = summarize(results)
    targets = [
        Target(metric=metric, label=text, minimum=minimum, actual=getattr(summary, metric))
        for metric, text, minimum in SCOPE_TARGETS
    ]
    return EvalReport(
        day=day,
        label=label,
        dataset=dataset.as_posix(),
        dataset_version=version,
        targets=targets,
        summary=summary,
        results=list(results),
    )


def render_markdown(report: EvalReport) -> str:
    summary = report.summary
    empty = NOT_AVAILABLE if summary.empty_accuracy is None else f"{summary.empty_accuracy:.2f}"
    lines = [
        f"# Search eval — {report.day.isoformat()} — {report.label}",
        "",
        f"Dataset `{report.dataset}` (version {report.dataset_version}), run by `make eval`. "
        "Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the "
        "one mixed list `GET /search` returns (decision D-034).",
        "",
        "| Metric | Target | Actual | Met |",
        "|---|---|---|---|",
        *(_target_row(target) for target in report.targets),
        "",
        f"{summary.queries_passed} of {summary.queries} queries pass all their expectations.",
        "",
        f"Counts include {summary.ranked_queries} ranked, {summary.document_queries} document, "
        f"{summary.client_queries} client. No-match accuracy "
        f"{empty} (n={summary.empty_queries}).",
        "",
        *_exhaustive_metrics(summary),
        "## Queries",
        "",
        "| Query | Kind | q | Pass | Rank of expected | Top results |",
        "|---|---|---|---|---|---|",
        *(_query_row(result) for result in report.results),
        "",
        "## Failing expectations",
        "",
        *(_failures(report.results) or ["None."]),
    ]
    return "\n".join(lines) + "\n"


def write_report(report: EvalReport, directory: Path) -> tuple[Path, Path]:
    """Write a dated report pair, numbering repeat runs so prior measurements survive."""
    stem = f"{report.day.isoformat()}-search"
    markdown, data = directory / f"{stem}.md", directory / f"{stem}.json"
    run = 1
    try:
        while markdown.exists() or data.exists():
            run += 1
            markdown, data = directory / f"{stem}-{run}.md", directory / f"{stem}-{run}.json"
        directory.mkdir(parents=True, exist_ok=True)
        markdown.write_text(render_markdown(report), encoding="utf-8")
        data.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise EvalError(f"cannot write the report to {directory}: {exc.strerror}") from exc
    return markdown, data


def _target_row(target: Target) -> str:
    actual = NOT_AVAILABLE if target.actual is None else f"{target.actual:.2f}"
    met = NONE if target.met is None else ("✅" if target.met else "❌")
    return f"| {target.label} | ≥ {target.minimum:.2f} | {actual} | {met} |"


def _query_row(result: QueryResult) -> str:
    ranks = ", ".join(f"{key} {rank or NONE}" for key, rank in result.ranks.items()) or NONE
    top = ", ".join(result.top[:TOP_SHOWN]) or NONE
    passed = "✅" if result.passed else "❌"
    return f"| {result.id} | {result.kind} | {_cell(result.q)} | {passed} | {ranks} | {top} |"


def _failures(results: Sequence[QueryResult]) -> list[str]:
    return [
        f"- `{result.id}` (`{result.q}`): {check.name} [{', '.join(check.expected)}]"
        for result in results
        for check in result.checks
        if not check.passed
    ]


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _exhaustive_metrics(summary: EvalSummary) -> list[str]:
    if summary.precision_at_5 is None or summary.exhaustive_recall_at_5 is None:
        return []
    return [
        f"Exhaustively labelled queries (n={summary.exhaustive_queries}) · "
        f"precision among returned top five {summary.precision_at_5:.3f}, "
        f"required recall@5 {summary.exhaustive_recall_at_5:.3f}. "
        "Optional matches count toward precision only. Empty returns score zero.",
        "",
    ]
