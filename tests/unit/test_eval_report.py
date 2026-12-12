"""The eval report: `docs/SCOPE.md` targets in the header, then per-query results; written as
`<date>-search.md` (for people) and `<date>-search.json` (for diffs between runs)."""

from datetime import date
from pathlib import Path

import pytest

from evals.golden import EvalError, GoldenQuery
from evals.metrics import evaluate_query
from evals.report import EvalReport, build_report, render_markdown, write_report

DAY = date(2026, 12, 12)


def _report() -> EvalReport:
    passing = GoldenQuery(id="brief-client", q="NevisWealth", kind="client", expect_top=["jd"])
    failing = GoldenQuery(
        id="doc-paraphrase", q="shares | vesting", kind="document", expect_any_top3=["rsu"]
    )
    results = [
        evaluate_query(passing, ["jd", "jane"]),
        evaluate_query(failing, ["a", "b", "c", "d", "rsu"]),
    ]
    return build_report(results, day=DAY, label="baseline", dataset=Path("golden.json"), version=1)


def test_targets_come_from_scope_and_say_whether_they_are_met():
    report = _report()

    assert [(t.metric, t.minimum, t.actual, t.met) for t in report.targets] == [
        ("document_recall_at_5", 0.9, 1.0, True),
        ("mrr", 0.7, pytest.approx(0.6), False),
        ("client_top_1", 0.9, 1.0, True),
    ]


def test_markdown_header_names_the_run_and_the_scope_targets():
    markdown = render_markdown(_report())

    assert markdown.startswith("# Search eval — 2026-12-12 — baseline")
    assert "[`docs/SCOPE.md`](../SCOPE.md)" in markdown
    assert "| MRR | ≥ 0.70 | 0.60 | ❌ |" in markdown
    assert "| Document recall@5 | ≥ 0.90 | 1.00 | ✅ |" in markdown
    assert "1 of 2 queries pass" in markdown


def test_markdown_lists_every_query_with_ranks_and_failing_expectations():
    markdown = render_markdown(_report())

    assert "| brief-client | client | NevisWealth | ✅ | jd 1 | jd, jane |" in markdown
    assert "| doc-paraphrase | document | shares \\| vesting | ❌ | rsu 5 |" in markdown
    assert "- `doc-paraphrase` (`shares | vesting`): expect_any_top3 [rsu]" in markdown


def test_a_metric_without_queries_shows_as_not_available():
    query = GoldenQuery(id="none", q="quantum", kind="any", expect_empty=True)
    report = build_report(
        [evaluate_query(query, [])], day=DAY, label="x", dataset=Path("g.json"), version=1
    )

    assert "| MRR | ≥ 0.70 | n/a | — |" in render_markdown(report)
    assert all(t.met is None for t in report.targets)
    assert "| none | any | quantum | ✅ | — | — |" in render_markdown(report)


def test_writes_dated_markdown_and_json_that_round_trips(tmp_path):
    report = _report()

    markdown, data = write_report(report, tmp_path / "evals")

    assert (markdown.name, data.name) == ("2026-12-12-search.md", "2026-12-12-search.json")
    assert markdown.read_text(encoding="utf-8") == render_markdown(report)
    assert EvalReport.model_validate_json(data.read_text(encoding="utf-8")) == report


def test_an_unwritable_output_directory_is_an_eval_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")

    with pytest.raises(EvalError, match="cannot write the report"):
        write_report(_report(), blocker / "evals")


def test_same_day_reports_preserve_the_baseline(tmp_path):
    baseline, data = write_report(_report(), tmp_path)
    second = _report().model_copy(update={"label": "hybrid"})
    markdown, hybrid_data = write_report(second, tmp_path)

    assert markdown.name == "2026-12-12-search-2.md"
    assert hybrid_data.name == "2026-12-12-search-2.json"
    assert baseline.read_text() == render_markdown(_report())
    assert EvalReport.model_validate_json(data.read_text()) == _report()


def test_passing_ranking_targets_do_not_hide_a_false_positive():
    query = GoldenQuery(id="none", q="unrelated", kind="client", expect_empty=True)
    results = [
        _report().results[0],
        evaluate_query(
            GoldenQuery(id="bill", q="bill", kind="document", expect_top=["bill"]), ["bill"]
        ),
        evaluate_query(query, ["jo"]),
    ]
    report = build_report(results, day=DAY, label="test", dataset=Path("test"), version=2)
    assert all(t.met for t in report.targets)
    md = render_markdown(report)
    assert "No-match accuracy 0.00 (n=1)" in md
    assert "2 ranked, 1 document, 1 client" in md
