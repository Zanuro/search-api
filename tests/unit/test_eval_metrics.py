"""`make eval` metrics (PRD 002 story 20): pure functions over ranked fixture keys.

Ranks are 1-based positions in the one mixed result list an advisor sees (D-034).
"""

import pytest

from evals.golden import GoldenQuery
from evals.metrics import (
    evaluate_query,
    recall_at_k,
    reciprocal_rank,
    summarize,
)


def _query(**fields) -> GoldenQuery:
    return GoldenQuery.model_validate({"id": "q", "q": "text", "kind": "document", **fields})


class TestRecallAtK:
    def test_share_of_relevant_items_found_in_the_first_k(self):
        assert recall_at_k(["a", "x", "b", "y"], ["a", "b", "c", "d"], k=3) == 0.5

    def test_items_after_k_do_not_count(self):
        assert recall_at_k(["x", "y", "a"], ["a"], k=2) == 0.0

    def test_all_found_is_one(self):
        assert recall_at_k(["b", "a"], ["a", "b"], k=5) == 1.0

    def test_no_relevant_items_is_a_caller_error(self):
        with pytest.raises(ValueError, match="relevant"):
            recall_at_k(["a"], [], k=5)


class TestReciprocalRank:
    def test_one_over_the_rank_of_the_first_relevant_item(self):
        assert reciprocal_rank(["x", "y", "b", "a"], ["a", "b"]) == pytest.approx(1 / 3)

    def test_top_hit_relevant_is_one(self):
        assert reciprocal_rank(["a", "x"], ["a"]) == 1.0

    def test_nothing_relevant_found_is_zero(self):
        assert reciprocal_rank(["x", "y"], ["a"]) == 0.0

    def test_no_relevant_items_is_a_caller_error(self):
        with pytest.raises(ValueError, match="relevant"):
            reciprocal_rank(["a"], [])


class TestExpectations:
    def test_expect_top_needs_the_expected_items_first(self):
        query = _query(expect_top=["a"])

        assert evaluate_query(query, ["a", "x"]).passed
        assert not evaluate_query(query, ["x", "a"]).passed

    @pytest.mark.parametrize(("name", "k"), [("expect_any_top3", 3), ("expect_any_top5", 5)])
    def test_expect_any_top_k_needs_one_expected_item_within_k(self, name, k):
        query = _query(**{name: ["a", "b"]})
        filler = [f"x{i}" for i in range(k - 1)]

        assert evaluate_query(query, [*filler, "b"]).passed
        assert not evaluate_query(query, [*filler, "x", "a"]).passed

    def test_expect_top3_include_needs_every_listed_item_in_the_top_3(self):
        query = _query(expect_top3_include=["a", "b"])

        assert evaluate_query(query, ["b", "x", "a"]).passed
        assert not evaluate_query(query, ["b", "x", "y", "a"]).passed

    def test_expect_empty_passes_only_on_no_results(self):
        query = _query(kind="any", expect_empty=True)

        assert evaluate_query(query, []).passed
        assert not evaluate_query(query, ["x"]).passed

    def test_every_expectation_of_a_query_is_reported_and_all_must_pass(self):
        query = _query(expect_any_top5=["a", "b"], expect_top3_include=["a"])

        result = evaluate_query(query, ["x", "y", "z", "a"])

        assert [(check.name, check.passed) for check in result.checks] == [
            ("expect_any_top5", True),
            ("expect_top3_include", False),
        ]
        assert not result.passed


class TestQueryResult:
    def test_ranks_of_every_relevant_item_none_when_missing(self):
        result = evaluate_query(_query(expect_any_top5=["a", "b"]), ["x", "b"])

        assert result.ranks == {"a": None, "b": 2}

    def test_metrics_use_the_union_of_expected_items(self):
        query = _query(expect_any_top5=["a", "b"], expect_top3_include=["c"])

        result = evaluate_query(query, ["c", "x", "a"])

        assert result.recall_at_5 == pytest.approx(2 / 3)
        assert result.reciprocal_rank == 1.0

    def test_an_expect_empty_query_has_no_ranking_metrics(self):
        result = evaluate_query(_query(kind="any", expect_empty=True), ["x"])

        assert result.recall_at_5 is None
        assert result.reciprocal_rank is None

    def test_keeps_the_top_results_for_the_report(self):
        keys = [f"k{i}" for i in range(12)]

        assert evaluate_query(_query(expect_top=["k0"]), keys).top == keys[:10]


class TestSummary:
    def test_document_recall_mrr_and_client_top_1(self):
        results = [
            evaluate_query(_query(id="d1", expect_any_top5=["a", "b"]), ["a", "x"]),  # R .5 RR 1
            evaluate_query(_query(id="d2", expect_any_top3=["c"]), ["x", "y", "z", "c"]),  # fails
            evaluate_query(_query(id="c1", kind="client", expect_top=["j"]), ["j"]),  # RR 1
            evaluate_query(_query(id="c2", kind="client", expect_any_top3=["k"]), ["x", "k"]),
            evaluate_query(_query(id="n", kind="any", expect_empty=True), []),
        ]

        summary = summarize(results)

        assert summary.document_recall_at_5 == pytest.approx(0.75)
        assert summary.mrr == pytest.approx((1 + 0.25 + 1 + 0.5) / 4)
        assert summary.client_top_1 == 0.5
        assert (summary.queries_passed, summary.queries) == (4, 5)

    def test_a_kind_with_no_queries_has_no_metric(self):
        summary = summarize([evaluate_query(_query(kind="any", expect_empty=True), [])])

        assert summary.document_recall_at_5 is None
        assert summary.mrr is None
        assert summary.client_top_1 is None


def test_mixed_example_requires_the_client_first_and_an_owned_matching_document():
    from evals.golden import load_eval_dataset
    from search_api.seed import DEFAULT_DATASET

    query = next(
        q for q in load_eval_dataset(DEFAULT_DATASET).queries if q.id == "mixed-name-and-docs"
    )
    assert evaluate_query(query, ["sofia_rossi", "sr_inheritance"]).passed
    assert not evaluate_query(query, ["sofia_rossi"]).passed
    assert not evaluate_query(query, ["sr_inheritance", "sofia_rossi"]).passed
    assert not evaluate_query(query, ["sofia_rossi", "jd_utility"]).passed


def test_no_match_is_scored_separately_from_positive_queries():
    results = [
        evaluate_query(_query(kind="client", expect_top=["jo"]), ["jo"]),
        evaluate_query(_query(kind="client", expect_empty=True), []),
        evaluate_query(_query(kind="document", expect_empty=True), ["wrong"]),
    ]
    summary = summarize(results)
    assert summary.client_top_1 == 1
    assert summary.mrr == 1
    assert summary.document_recall_at_5 is None
    assert summary.empty_accuracy == 0.5
    assert (
        summary.client_queries,
        summary.document_queries,
        summary.ranked_queries,
        summary.empty_queries,
    ) == (1, 0, 1, 2)


def test_exhaustive_labels_penalize_both_omissions_and_noise():
    query = _query(expect_exact_top5=["a", "b"], allow_top5=["owner"])
    result = evaluate_query(query, ["a", "other", "owner"])
    assert not result.passed
    assert result.precision_at_5 == pytest.approx(2 / 3)
    assert result.recall_at_5 == 0.5
    assert not evaluate_query(query, ["a", "b", "noise"]).passed
    assert not evaluate_query(query, ["a"]).passed
    assert evaluate_query(query, ["owner", "b", "a"]).passed
    assert evaluate_query(_query(expect_top=["a"]), ["a", "other"]).precision_at_5 is None


def test_relevance_dataset_covers_the_same_corpus_and_excludes_negatives_from_precision():
    from pathlib import Path

    from evals.golden import load_eval_dataset

    base = Path("evals/datasets")
    frozen = load_eval_dataset(base / "search_relevance.json")
    golden = load_eval_dataset(base / "search_golden.json")
    assert frozen.clients == golden.clients and frozen.documents == golden.documents
    assert len(frozen.queries) == 20
    results = [evaluate_query(q, q.relevant) for q in frozen.queries]
    summary = summarize(results)
    assert summary.queries_passed == 20 and summary.exhaustive_queries == 16
    assert summary.precision_at_5 == summary.exhaustive_recall_at_5 == 1
