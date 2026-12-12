"""The comparison report: quality per dataset at each model's best floor and at 0.67, the floor
sweep, cost (latency, size, memory, Vercel fit, licence), what was skipped, and a recommendation
with a migration sketch. Written as `<date>-embeddings.md` and `.json`."""

import json
from datetime import date

import pytest

from evals.embeddings.candidates import Family, Skipped
from evals.embeddings.report import (
    VERCEL_LIMIT_BYTES,
    DatasetInfo,
    EmbeddingReport,
    Failure,
    ModelRun,
    recommend,
    render_markdown,
    write_report,
)
from evals.embeddings.scoring import ChannelScores, DatasetScore
from evals.golden import EvalError

DAY = date(2026, 12, 12)
DATASETS = ("golden", "held-out", "multilingual")
BASELINE = "BAAI/bge-small-en-v1.5 (production)"


def _scores(mrr: float, passed: int = 17, fps: int = 0) -> ChannelScores:
    return ChannelScores(
        recall_at_5=1.0,
        mrr=mrr,
        client_top_1=1.0,
        passed=passed,
        queries=18,
        negatives=1,
        negative_false_positives=fps,
    )


def _run(
    label: str,
    *,
    family: Family = "english",
    mrr: dict[str, float] | None = None,
    golden_passed: int = 17,
    size_mb: int = 67,
    dimension: int = 384,
    best_floor: float = 0.67,
) -> ModelRun:
    mrr = {"golden": 0.9, "held-out": 0.8, "multilingual": 0.3} | (mrr or {})
    scores = [
        DatasetScore(
            dataset=name,
            floor=floor,
            hybrid=_scores(mrr[name], golden_passed if name == "golden" else 15),
            semantic=_scores(mrr[name] - 0.1),
        )
        for floor in sorted({0.67, best_floor})
        for name in DATASETS
    ]
    return ModelRun(
        label=label,
        model=label.split(" ")[0],
        family=family,
        query_prefix="",
        passage_prefix="",
        custom=False,
        license="mit",
        dimension=dimension,
        size_bytes=size_mb * 1_000_000,
        cold_load_s=0.3,
        base_rss_bytes=150_000_000,
        peak_rss_bytes=400_000_000,
        query_ms_median=8.0,
        query_ms_p95=12.0,
        chunk_ms=9.5,
        chunks=60,
        best_floor=best_floor,
        scores=scores,
    )


def _recommend(runs: list[ModelRun]):
    return recommend(
        runs, baseline=BASELINE, tuning="golden", heldout="held-out", multilingual="multilingual"
    )


def test_a_model_fits_vercel_when_the_dependencies_plus_its_files_stay_under_500_mb():
    assert _run("small", size_mb=67).fits_vercel
    assert not _run("large", size_mb=2240).fits_vercel
    assert _run("small", size_mb=67).bundle_bytes < VERCEL_LIMIT_BYTES


def test_keep_the_baseline_when_no_candidate_clearly_beats_it_on_held_out_queries():
    # +0.07 MRR is one query of 17 moving up: noise, not a reason to re-embed everything.
    runs = [_run(BASELINE), _run("BAAI/bge-base-en-v1.5", mrr={"held-out": 0.87})]

    recommendation = _recommend(runs)

    assert (recommendation.verdict, recommendation.english) == ("keep", BASELINE)


def test_switch_to_a_candidate_that_fits_vercel_and_wins_held_out_without_losing_golden():
    better = _run("snowflake/snowflake-arctic-embed-s", mrr={"held-out": 0.9})
    too_big = _run("thenlper/gte-large", mrr={"held-out": 0.95}, size_mb=1200)
    loses_golden = _run("x/y", mrr={"held-out": 0.95}, golden_passed=16)

    recommendation = _recommend([_run(BASELINE), better, too_big, loses_golden])

    assert (recommendation.verdict, recommendation.english) == ("switch", better.label)


def test_a_multilingual_model_is_named_only_if_it_fits_and_clearly_wins_multilingual():
    fits = _run("p/multi-small", family="multilingual", mrr={"multilingual": 0.7})
    large = _run(
        "intfloat/multilingual-e5-large",
        family="multilingual",
        size_mb=2240,
        mrr={"multilingual": 0.9},
    )

    recommendation = _recommend([_run(BASELINE), fits, large])

    assert recommendation.multilingual == fits.label
    assert any("multilingual-e5-large" in reason for reason in recommendation.reasons)


def test_the_baseline_must_be_among_the_runs():
    with pytest.raises(EvalError, match="baseline"):
        _recommend([_run("other")])


def _report(runs: list[ModelRun]) -> EmbeddingReport:
    return EmbeddingReport(
        day=DAY,
        fastembed_version="0.9.1",
        threads=2,
        machine="arm64, 12 CPUs",
        baseline=BASELINE,
        production_floor=0.67,
        datasets=[
            DatasetInfo(name=name, path=f"evals/datasets/{name}.json", queries=18)
            for name in DATASETS
        ],
        floors=[0.67, 0.75],
        runs=runs,
        failures=[Failure(label="acme/broken", reason="worker exited with code 1")],
        skipped=[Skipped(model="BAAI/bge-m3", reason="not in fastembed 0.9.1")],
        recommendation=_recommend(runs),
    )


def test_markdown_has_quality_cost_sweep_skips_and_a_recommendation():
    runs = [
        _run(BASELINE),
        _run("nomic-ai/nomic-embed-text-v1.5", dimension=768, best_floor=0.75, size_mb=520),
    ]

    markdown = render_markdown(_report(runs))

    for heading in (
        "## Quality at each model's best golden floor",
        "## Quality at the production floor 0.67",
        "## Semantic channel only",
        "## Cost",
        "## Floor sweep (golden)",
        "## Skipped and failed",
        "## Recommendation",
        "## Migration sketch",
    ):
        assert heading in markdown
    assert "| nomic-ai/nomic-embed-text-v1.5 | 0.75 |" in markdown
    assert "`BAAI/bge-m3`: not in fastembed 0.9.1" in markdown
    assert "`acme/broken`: worker exited with code 1" in markdown
    assert "English-only" in markdown  # FTS and the concept map cannot help other languages
    assert "**Keep**" in markdown


def test_the_cost_table_shows_size_vercel_fit_memory_latency_and_licence():
    markdown = render_markdown(_report([_run(BASELINE)]))

    row = next(line for line in markdown.splitlines() if line.startswith(f"| {BASELINE} | 384 |"))
    assert "| 67 |" in row and "| yes (265 MB) |" in row
    assert "| 400 (150) |" in row and "| 8.0 |" in row and "| 9.5 |" in row and "| mit |" in row


def test_the_migration_sketch_adds_a_column_when_the_dimension_changes():
    multi = _run(
        "intfloat/multilingual-e5-small",
        family="multilingual",
        dimension=768,
        mrr={"multilingual": 0.8},
    )

    markdown = render_markdown(_report([_run(BASELINE), multi]))

    sketch = markdown.split("## Migration sketch", 1)[1]
    assert "vector(768)" in sketch and "HNSW" in sketch and "re-embed" in sketch.lower()


def test_write_report_numbers_repeat_runs_and_keeps_the_json_in_step(tmp_path):
    report = _report([_run(BASELINE)])

    first = write_report(report, tmp_path)
    second = write_report(report, tmp_path)

    assert [p.name for p in first] == ["2026-12-12-embeddings.md", "2026-12-12-embeddings.json"]
    assert [p.name for p in second] == [
        "2026-12-12-embeddings-2.md",
        "2026-12-12-embeddings-2.json",
    ]
    assert json.loads(first[1].read_text())["runs"][0]["fits_vercel"] is True


def test_the_multilingual_set_is_broken_down_by_query_language():
    run = _run(BASELINE)
    languages = {"es": _scores(0.5, passed=4), "en": _scores(0.9, passed=5)}
    scores = [
        s.model_copy(update={"languages": languages}) if s.dataset == "multilingual" else s
        for s in run.scores
    ]

    markdown = render_markdown(_report([run.model_copy(update={"scores": scores})]))

    section = markdown.split("## Multilingual by query language", 1)[1].split("##", 1)[0]
    assert "| Model | es | en |" in section
    assert f"| {BASELINE} | 0.50 · 4/18 | 0.90 · 5/18 |" in section
