"""The embedding comparison report (pure): quality, floor sweep, cost, skips, a recommendation and
a migration sketch. Written as `<date>-embeddings.md` (to read) and `.json` (to diff runs)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, computed_field

from evals.embeddings.candidates import Family, Skipped
from evals.embeddings.scoring import ChannelScores, DatasetScore
from evals.golden import EvalError

# docs/deployment.md § Vercel embedding measurements: the bundled function was 265.62 MB before
# optimization, 67,179,163 bytes of it the bge-small snapshot. The rest is the dependency set.
VERCEL_LIMIT_BYTES = 500_000_000
VERCEL_DEPENDENCIES_BYTES = 265_620_000 - 67_179_163
# One query of about 17 moving to rank 1 adds up to 0.06 MRR: a switch needs about two.
MARGIN = 0.1
# Float slack so a gain of exactly MARGIN counts.
EPSILON = 1e-9
MB = 1_000_000
NOT_AVAILABLE = "n/a"
TUNING, HELDOUT, MULTILINGUAL = "golden", "held-out", "multilingual"


class ModelRun(BaseModel):
    """Everything measured for one candidate in its own worker process."""

    label: str
    model: str
    family: Family
    query_prefix: str
    passage_prefix: str
    custom: bool
    license: str
    dimension: int
    size_bytes: int
    cold_load_s: float
    base_rss_bytes: int
    peak_rss_bytes: int
    query_ms_median: float
    query_ms_p95: float
    chunk_ms: float
    chunks: int
    best_floor: float
    scores: list[DatasetScore]

    @computed_field
    @property
    def bundle_bytes(self) -> int:
        return VERCEL_DEPENDENCIES_BYTES + self.size_bytes

    @computed_field
    @property
    def fits_vercel(self) -> bool:
        return self.bundle_bytes <= VERCEL_LIMIT_BYTES

    def at(self, dataset: str, floor: float | None = None) -> DatasetScore:
        """Scores on `dataset` at `floor` (default: the model's best golden floor)."""
        wanted = self.best_floor if floor is None else floor
        for score in self.scores:
            if score.dataset == dataset and score.floor == wanted:
                return score
        raise EvalError(f"{self.label}: no score for {dataset} at floor {wanted}")

    def false_positives(self, datasets: Sequence[str]) -> int:
        return sum(self.at(name).hybrid.negative_false_positives for name in datasets)


class Failure(BaseModel):
    label: str
    reason: str


class DatasetInfo(BaseModel):
    name: str
    path: str
    queries: int


class Recommendation(BaseModel):
    verdict: Literal["keep", "switch"]
    english: str
    multilingual: str | None
    reasons: list[str]


class EmbeddingReport(BaseModel):
    day: date
    fastembed_version: str
    threads: int
    machine: str
    baseline: str
    production_floor: float
    datasets: list[DatasetInfo]
    floors: list[float]
    runs: list[ModelRun]
    failures: list[Failure]
    skipped: list[Skipped]
    recommendation: Recommendation
    tuning: str = TUNING
    heldout: str = HELDOUT
    multilingual: str = MULTILINGUAL


@dataclass(frozen=True)
class _Roles:
    """Which dataset tunes the floor, which is held out, which is multilingual."""

    tuning: str
    heldout: str
    multilingual: str


def recommend(
    runs: Sequence[ModelRun], *, baseline: str, tuning: str, heldout: str, multilingual: str
) -> Recommendation:
    """Keep the baseline unless a candidate that fits Vercel passes as many golden queries, adds
    no false positives and beats it on the held-out set by at least MARGIN MRR. Name a
    multilingual option only if it fits Vercel, beats the baseline on the multilingual set by
    MARGIN and loses at most one golden query and MARGIN held-out MRR. Best floors throughout."""
    base = next((run for run in runs if run.label == baseline), None)
    if base is None:
        raise EvalError(f"the baseline {baseline} did not run")
    roles = _Roles(tuning, heldout, multilingual)
    fitting = [run for run in runs if run.fits_vercel and run.label != baseline]
    english = [r for r in fitting if r.family == "english" and _english_win(r, base, roles)]
    pick = max(english, key=lambda r: (_mrr(r, heldout), -r.size_bytes), default=None)
    multi = [r for r in fitting if _multilingual_win(r, base, roles)]
    multi_pick = max(multi, key=lambda r: (_mrr(r, multilingual), -r.size_bytes), default=None)
    top = max(runs, key=lambda run: _mrr(run, multilingual))
    reasons = [
        f"Baseline at its best floor {base.best_floor:.2f}: {_summary(base, roles)}.",
        f"Best multilingual MRR overall: {top.label} {_mrr(top, multilingual):.2f} "
        f"({'fits' if top.fits_vercel else 'does not fit'} Vercel, "
        f"{top.bundle_bytes / MB:.0f} MB bundle).",
        *(f"{run.label}: {_summary(run, roles)}." for run in (pick, multi_pick) if run),
    ]
    return Recommendation(
        verdict="switch" if pick else "keep",
        english=pick.label if pick else baseline,
        multilingual=multi_pick.label if multi_pick else None,
        reasons=reasons,
    )


def _mrr(run: ModelRun, dataset: str) -> float:
    return run.at(dataset).hybrid.mrr or 0.0


def _english_win(run: ModelRun, base: ModelRun, roles: _Roles) -> bool:
    datasets = (roles.tuning, roles.heldout, roles.multilingual)
    return (
        run.at(roles.tuning).hybrid.passed >= base.at(roles.tuning).hybrid.passed
        and run.false_positives(datasets) <= base.false_positives(datasets)
        and _mrr(run, roles.heldout) - _mrr(base, roles.heldout) >= MARGIN - EPSILON
        and (run.at(roles.heldout).hybrid.recall_at_5 or 0)
        >= (base.at(roles.heldout).hybrid.recall_at_5 or 0)
    )


def _multilingual_win(run: ModelRun, base: ModelRun, roles: _Roles) -> bool:
    return (
        _mrr(run, roles.multilingual) - _mrr(base, roles.multilingual) >= MARGIN - EPSILON
        and run.at(roles.tuning).hybrid.passed >= base.at(roles.tuning).hybrid.passed - 1
        and _mrr(base, roles.heldout) - _mrr(run, roles.heldout) <= MARGIN + EPSILON
    )


def _summary(run: ModelRun, roles: _Roles) -> str:
    golden = run.at(roles.tuning).hybrid
    return (
        f"{golden.passed}/{golden.queries} {roles.tuning} queries pass "
        f"(client top-1 {_number(golden.client_top_1)}), "
        f"{roles.heldout} MRR {_mrr(run, roles.heldout):.2f}, "
        f"{roles.multilingual} MRR {_mrr(run, roles.multilingual):.2f}"
    )


def render_markdown(report: EmbeddingReport) -> str:
    lines = [
        f"# Embedding model benchmark — {report.day.isoformat()}",
        "",
        *_setup(report),
        "",
        "## Quality at each model's best golden floor",
        "",
        *_quality(report, best=True),
        "",
        f"## Quality at the production floor {report.production_floor:.2f}",
        "",
        *_quality(report, best=False),
        "",
        "## Multilingual by query language",
        "",
        *_languages(report),
        "",
        "## Semantic channel only",
        "",
        *_semantic(report),
        "",
        "## Cost",
        "",
        *_cost(report),
        "",
        f"## Floor sweep ({report.tuning})",
        "",
        *_sweep(report),
        "",
        "## Skipped and failed",
        "",
        *_skips(report),
        "",
        "## Recommendation",
        "",
        *_recommendation(report),
        "",
        "## Migration sketch",
        "",
        *_migration(report),
    ]
    return "\n".join(lines) + "\n"


def write_report(report: EmbeddingReport, directory: Path) -> tuple[Path, Path]:
    """Write a dated report pair, numbering repeat runs so prior measurements survive."""
    stem = f"{report.day.isoformat()}-embeddings"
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


def _setup(report: EmbeddingReport) -> list[str]:
    datasets = ", ".join(f"{d.name} (`{d.path}`, {d.queries} queries)" for d in report.datasets)
    return [
        "Run by `make eval-embeddings`. Each model gets a fresh database per dataset (schema "
        "migrated with the model's own `vector(N)` in memory; production stays `vector(384)`), "
        "ingests the seed through the API and answers every query through `GET /search` — the "
        "same hybrid pipeline as production (lexical FTS + concept map + pgvector, RRF k=60). "
        "Only the embedding model, its documented prefixes and the semantic floor change.",
        "",
        f"Datasets: {datasets}. The floor is swept on {report.tuning} only; the others are "
        f"reported at that floor and at the production {report.production_floor:.2f}, never "
        "tuned on. Full-text search (`english`) and the concept map are English-only, so any "
        "multilingual gain comes from the embeddings alone.",
        "",
        f"fastembed {report.fastembed_version}, {report.threads} ONNX threads, {report.machine}. "
        "Cells: recall@5 / MRR / client top-1 · passing queries. Negative FPs: negative "
        f"queries that returned anything ({' / '.join(d.name for d in report.datasets)}). "
        "Baseline: production configuration.",
    ]


def _cell(scores: ChannelScores, *, clients: bool = True) -> str:
    parts = [_number(scores.recall_at_5), _number(scores.mrr)]
    if clients:
        parts.append(_number(scores.client_top_1))
    return " / ".join(parts) + (f" · {scores.passed}/{scores.queries}" if clients else "")


def _quality(report: EmbeddingReport, *, best: bool) -> list[str]:
    names = [d.name for d in report.datasets]
    rows = []
    for run in report.runs:
        floor = run.best_floor if best else report.production_floor
        cells = [_cell(run.at(name, floor).hybrid) for name in names]
        fps = "/".join(str(run.at(name, floor).hybrid.negative_false_positives) for name in names)
        rows.append(f"| {run.label} | {floor:.2f} | {' | '.join(cells)} | {fps} |")
    return [
        f"| Model | Floor | {' | '.join(names)} | Negative FPs |",
        f"|---|---|{'---|' * len(names)}---|",
        *rows,
    ]


def _languages(report: EmbeddingReport) -> list[str]:
    scores = [run.at(report.multilingual).languages for run in report.runs]
    languages = list(dict.fromkeys(language for groups in scores for language in groups))
    rows = []
    for run, groups in zip(report.runs, scores, strict=True):
        cells = [
            f"{_number(groups[name].mrr)} · {groups[name].passed}/{groups[name].queries}"
            if name in groups
            else NOT_AVAILABLE
            for name in languages
        ]
        rows.append(f"| {run.label} | {' | '.join(cells)} |")
    return [
        f"The full pipeline on the {report.multilingual} set at each model's best floor, by query "
        "language (`en` = English queries over the non-English documents). Cells: MRR · passing "
        "queries, negatives included.",
        "",
        f"| Model | {' | '.join(languages)} |",
        f"|---|{'---|' * len(languages)}",
        *rows,
    ]


def _semantic(report: EmbeddingReport) -> list[str]:
    names = [d.name for d in report.datasets]
    rows = []
    for run in report.runs:
        scores = [run.at(name).semantic for name in names]
        cells = [_cell(score, clients=False) for score in scores]
        fps = "/".join(str(score.negative_false_positives) for score in scores)
        rows.append(f"| {run.label} | {run.best_floor:.2f} | {' | '.join(cells)} | {fps} |")
    return [
        "Document and negative queries ranked by the nearest passages alone (at or above the "
        "model's best floor). Cells: recall@5 / MRR.",
        "",
        f"| Model | Floor | {' | '.join(names)} | Negative FPs |",
        f"|---|---|{'---|' * len(names)}---|",
        *rows,
    ]


def _cost(report: EmbeddingReport) -> list[str]:
    rows = [
        f"| {run.label} | {run.dimension} | {run.size_bytes / MB:.0f} | "
        f"{'yes' if run.fits_vercel else 'no'} ({run.bundle_bytes / MB:.0f} MB) | "
        f"{run.cold_load_s:.2f} | {run.peak_rss_bytes / MB:.0f} ({run.base_rss_bytes / MB:.0f}) | "
        f"{run.query_ms_median:.1f} | {run.chunk_ms:.1f} | {run.license} | "
        f"{_prefixes(run)} |"
        for run in report.runs
    ]
    return [
        f"Fits Vercel: {VERCEL_DEPENDENCIES_BYTES / MB:.0f} MB of dependencies (measured bundle "
        f"minus the bge-small snapshot, `docs/deployment.md`) plus the model files, against "
        f"{VERCEL_LIMIT_BYTES / MB:.0f} MB uncompressed. Cold load: model constructor in a fresh "
        "process, files already on local disk. Model files: the weights and tokenizer files "
        "the model loads. Peak RSS of the worker process, its RSS before the model loaded in "
        "brackets. Latency: median uncached query embedding and passage "
        "time per chunk (title + up to 200 words) during ingest.",
        "",
        "| Model | Dim | Model files MB | Fits Vercel (bundle) | Cold load s "
        "| Peak RSS MB (before) | Query ms | Per chunk ms | Licence | Prefixes (query / passage) |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *rows,
    ]


def _prefixes(run: ModelRun) -> str:
    if not run.query_prefix and not run.passage_prefix:
        return "none"
    return f"`{run.query_prefix.strip() or '—'}` / `{run.passage_prefix.strip() or '—'}`"


def _sweep(report: EmbeddingReport) -> list[str]:
    rows = []
    for run in report.runs:
        cells = []
        for floor in report.floors:
            point = next(
                (s for s in run.scores if s.dataset == report.tuning and s.floor == floor), None
            )
            cell = "—" if point is None else f"{point.hybrid.passed}·{_number(point.hybrid.mrr)}"
            cells.append(f"**{cell}**" if floor == run.best_floor else cell)
        rows.append(f"| {run.label} | {' | '.join(cells)} |")
    return [
        "Passing queries · MRR per floor; the chosen floor in bold (most passing, then fewest "
        "false positives, then MRR, then recall; ties → the middle floor).",
        "",
        f"| Model | {' | '.join(f'{floor:.2f}' for floor in report.floors)} |",
        f"|---|{'---|' * len(report.floors)}",
        *rows,
    ]


def _skips(report: EmbeddingReport) -> list[str]:
    lines = [f"- `{item.model}`: {item.reason}" for item in report.skipped]
    lines += [f"- `{item.label}`: {item.reason} (failed)" for item in report.failures]
    return lines or ["None."]


def _recommendation(report: EmbeddingReport) -> list[str]:
    rec = report.recommendation
    verdict = (
        f"**Keep** `{report.baseline}`."
        if rec.verdict == "keep"
        else f"**Switch** to `{rec.english}` (production unchanged until the owner decides)."
    )
    multi = (
        f"With a multilingual requirement: switch to `{rec.multilingual}`."
        if rec.multilingual
        else "With a multilingual requirement: no candidate that fits Vercel clears the bar."
    )
    rule = (
        f"Rule: a switch needs a model that fits Vercel, passes as many {report.tuning} queries, "
        f"adds no negative false positives and gains at least {MARGIN} {report.heldout} MRR, "
        "each model at its best floor. The datasets are small (17 to 32 queries): one query moving "
        "is noise, which is why the bar is about two."
    )
    return [verdict, "", multi, "", rule, "", *(f"- {reason}" for reason in rec.reasons)]


def _migration(report: EmbeddingReport) -> list[str]:
    target = _sketch_target(report)
    if target is None:
        return ["No switch target."]
    base = next(run for run in report.runs if run.label == report.baseline)
    chunk_bytes = target.dimension * 4
    fit = "fits" if target.fits_vercel else "does not fit: download to /tmp or use a container host"
    lines = [
        f"For `{target.label}` ({target.dimension} dimensions, {target.size_bytes / MB:.0f} MB, "
        f"best floor {target.best_floor:.2f}):",
        "",
        *_schema_steps(target, base),
    ]
    lines += [
        "- Settings: model name, prefixes and dimension together (today `MODEL` and the 384 "
        "check in `embeddings/fastembed.py`, the Fake's 384 and the migration).",
        f"- Floor: set `SEMANTIC_FLOOR` to {target.best_floor:.2f}, then `make eval` on the "
        "golden, held-out and multilingual sets before merging.",
        f"- Vercel: {target.bundle_bytes / MB:.0f} MB bundle of {VERCEL_LIMIT_BYTES / MB:.0f} MB "
        f"({fit}); cold load {target.cold_load_s:.2f} s locally vs {base.cold_load_s:.2f} s "
        f"for the baseline; peak RSS {target.peak_rss_bytes / MB:.0f} MB.",
        f"- Neon: {chunk_bytes} bytes per chunk vector ({chunk_bytes * 100_000 / MB:.0f} MB per "
        "100k chunks before the HNSW index, which roughly doubles it); the demo corpus has "
        f"about {base.chunks // max(len(report.datasets), 1)} chunks. Re-embedding costs "
        f"about {target.chunk_ms:.0f} ms of CPU per chunk.",
    ]
    return lines


def _schema_steps(target: ModelRun, base: ModelRun) -> list[str]:
    """Query prefix only, re-embed in place, or a new column: whichever the target needs."""
    if target.model == base.model and target.dimension == base.dimension:
        return [
            "1. Query prefix only: passages are unchanged, so no schema change and no re-embed. "
            f"Prepend `{target.query_prefix.strip()}` in the adapter's query path."
        ]
    if target.dimension == base.dimension:
        return [
            "1. Same `vector(384)` column: deploy the new model, then re-embed every chunk with "
            "`make reindex` (`search_api.reindex`). Until it finishes, queries and passages come "
            "from different models — do it in a maintenance window or into a shadow table."
        ]
    return [
        f"1. Migration: a nullable `embedding_v2 vector({target.dimension})` column on "
        "`document_chunks` (or a `document_chunks_v2` table); writes fill both columns.",
        "2. Re-embed job: `search_api.reindex` writes the new column, one document at a time.",
        "3. Build the HNSW index (`vector_cosine_ops`) on the new column with "
        "`CREATE INDEX CONCURRENTLY` after the backfill, then switch `nearest` to it.",
        "4. A later migration drops the 384 column and its index.",
    ]


def _sketch_target(report: EmbeddingReport) -> ModelRun | None:
    rec = report.recommendation
    wanted = rec.english if rec.verdict == "switch" else rec.multilingual
    by_label = {run.label: run for run in report.runs}
    if wanted in by_label:
        return by_label[wanted]
    multilingual = [run for run in report.runs if run.family == "multilingual"]
    return max(
        multilingual,
        key=lambda run: run.at(report.multilingual).hybrid.mrr or 0.0,
        default=None,
    )


def _number(value: float | None) -> str:
    return NOT_AVAILABLE if value is None else f"{value:.2f}"
