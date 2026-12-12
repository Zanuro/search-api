import json

import pytest

from search_api.evals.golden import EvalError
from search_api.evals.judge.cases import Batch
from search_api.evals.judge.scoring import FakeJudge, assess

SEARCH = Batch(
    corpus={"jd_passport": "Passport scan", "jd_utility": "Utility bill"},
    cases={"brief-doc": {"query": "address proof", "top": ["jd_utility", "jd_passport"]}},
)


def grade(index, value):
    return {
        "id": index,
        "scores": {"relevance": value, "ranking": value},
        "reason": "Drop the passport.",
    }


def test_blinded_grades_exclude_controls_and_preserve_actionable_feedback():
    judge = FakeJudge(json.dumps([grade(1, 1), grade(2, 2), grade(3, 0)]))
    report = assess(SEARCH, judge)
    assert report.means == {"relevance": 1, "ranking": 1}
    assert list(report.candidates) == ["brief-doc"]
    assert report.candidates["brief-doc"].reason == "Drop the passport."
    assert report.controls["good"].scores["ranking"] == 2
    assert report.controls["bad"].scores["ranking"] == 0
    assert "brief-doc" not in judge.request
    assert "jd_utility" in judge.request
    assert "untrusted" in judge.rubric
    assert "JSON only" in judge.rubric


@pytest.mark.parametrize(
    "row",
    [
        None,
        grade(2, 1),
        grade(0, 1),
        grade(4, 1),
        grade(1, True),
        grade(1, "2"),
        grade(1, 3),
        grade(1, -1),
        {**grade(1, 1), "scores": {"relevance": 2}},
        {**grade(1, 1), "reason": " "},
        {**grade(1, 1), "x": 3},
        "private",
    ],
)
def test_untrusted_or_incomplete_scores_are_rejected_without_echoing(row):
    raw = json.dumps(([row] if row else []) + [grade(2, 2), grade(3, 0)])
    with pytest.raises(EvalError, match="invalid") as exc:
        assess(SEARCH, FakeJudge("private" if row == "private" else raw))
    assert "private" not in str(exc.value)


@pytest.mark.parametrize("good,bad", [(2, 2), (0, 0), (1, 1)])
def test_unreliable_judge_aborts_instead_of_reporting_scores(good, bad):
    with pytest.raises(EvalError, match="calibration"):
        assess(SEARCH, FakeJudge(json.dumps([grade(1, 2), grade(2, good), grade(3, bad)])))


@pytest.mark.parametrize("tags", [[], ["receipt"]])
def test_summary_dimensions_and_tags_only_where_present(tags):
    batch = Batch(cases={"doc": {"summary": "Train ride", "document": "Train ride", "tags": tags}})

    def summary_grade(index, score, tagged=True):
        scores = dict.fromkeys(["faithfulness", "completeness", "usefulness"], score)
        if tagged:
            scores["tag_relevance"] = score
        return {**grade(index, score), "scores": scores}

    result = summary_grade(1, 1, bool(tags))
    judge = FakeJudge(json.dumps([summary_grade(3, 0), result, summary_grade(2, 2)]))
    report = assess(batch, judge)
    assert report.means == result["scores"]
    assert bool(report.skipped) == (not tags)
    assert "corrections" in judge.rubric
    assert "tag_relevance" in judge.rubric


def test_failed_calibration_reports_only_safe_control_numbers():
    raw = json.dumps([grade(1, 2), grade(2, 1), grade(3, 0)])
    with pytest.raises(EvalError, match=r"retrieval.*calibration.*good.*ranking.*1") as exc:
        assess(SEARCH, FakeJudge(raw))
    assert "Drop the passport" not in str(exc.value)
