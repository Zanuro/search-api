"""Per-model scores: recall@5, MRR, client top-1 and negative false positives per dataset and
floor, and the floor each model gets on the golden set (0.67 was tuned for bge-small)."""

import pytest

from evals.embeddings.adapters import EmbeddingTimings
from evals.embeddings.scoring import (
    SWEEP_FLOORS,
    ChannelScores,
    DatasetScore,
    best_floor,
    channel_scores,
    language_scores,
    latency,
)
from evals.golden import GoldenQuery
from evals.metrics import evaluate_query
from search_api.search.ranker import SEMANTIC_FLOOR

CLIENT = GoldenQuery(id="c", q="Jane Doe", kind="client", expect_top=["jane"])
DOC = GoldenQuery(id="d", q="address proof", kind="document", expect_any_top5=["bill", "lease"])
NEGATIVE = GoldenQuery(id="n", q="quantum chromodynamics", kind="any", expect_empty=True)


def test_channel_scores_count_negative_queries_that_returned_anything():
    results = [
        evaluate_query(CLIENT, ["jane"]),
        evaluate_query(DOC, ["x", "bill"]),
        evaluate_query(NEGATIVE, ["cap_table"]),
    ]

    scores = channel_scores(results)

    assert scores.model_dump() == {
        "recall_at_5": 0.5,
        "mrr": pytest.approx(0.75),
        "client_top_1": 1.0,
        "passed": 2,
        "queries": 3,
        "negatives": 1,
        "negative_false_positives": 1,
    }


def test_the_sweep_covers_the_production_floor_in_ascending_order():
    assert SEMANTIC_FLOOR in SWEEP_FLOORS
    assert list(SWEEP_FLOORS) == sorted(set(SWEEP_FLOORS))
    assert SWEEP_FLOORS[0] <= 0.3 and SWEEP_FLOORS[-1] >= 0.9


def _point(floor: float, passed: int, mrr: float, fps: int = 0) -> DatasetScore:
    scores = ChannelScores(
        recall_at_5=1.0,
        mrr=mrr,
        client_top_1=1.0,
        passed=passed,
        queries=18,
        negatives=1,
        negative_false_positives=fps,
    )
    return DatasetScore(dataset="golden", floor=floor, hybrid=scores, semantic=scores)


def test_the_best_floor_passes_the_most_queries_then_has_the_best_mrr():
    points = [_point(0.5, 16, 0.99), _point(0.6, 17, 0.90), _point(0.7, 17, 0.95)]

    assert best_floor(points) == 0.7


def test_fewer_false_positives_break_a_tie_before_mrr():
    points = [_point(0.5, 17, 0.99, fps=1), _point(0.6, 17, 0.95, fps=0)]

    assert best_floor(points) == 0.6


def test_a_plateau_of_equal_floors_resolves_to_its_middle():
    # The middle of the plateau leaves margin on both sides for unseen queries.
    points = [_point(f, 18, 0.97) for f in (0.55, 0.6, 0.65, 0.7, 0.75)] + [_point(0.8, 16, 0.9)]

    assert best_floor(points) == 0.65


def test_no_points_is_an_error_not_a_default():
    with pytest.raises(ValueError, match="no floor"):
        best_floor([])


def test_latency_is_the_median_query_and_the_mean_time_per_ingested_chunk():
    timings = EmbeddingTimings(
        query_seconds=[0.010, 0.008, 0.030, 0.009, 0.011], passage_seconds=0.6, chunks=40
    )

    result = latency(timings)

    assert result.query_ms_median == pytest.approx(10.0)
    assert result.query_ms_p95 == pytest.approx(30.0)
    assert result.chunk_ms == pytest.approx(15.0)


def test_latency_without_measurements_is_zero_not_a_crash():
    assert latency(EmbeddingTimings()).chunk_ms == 0.0


def test_an_even_plateau_leans_to_the_higher_floor():
    # Higher keeps unseen negative queries empty; bge-small ties at 0.65 and 0.67 on golden.
    points = [_point(0.65, 18, 0.97), _point(0.67, 18, 0.97), _point(0.7, 18, 0.94)]

    assert best_floor(points) == 0.67


def test_language_scores_group_multilingual_queries_by_their_id_prefix():
    spanish = GoldenQuery(
        id="es-address", q="comprobante de domicilio", kind="document", expect_any_top5=["bill"]
    )
    german = GoldenQuery(id="de-neg", q="Quantenchromodynamik", kind="any", expect_empty=True)
    results = [evaluate_query(spanish, ["x", "bill"]), evaluate_query(german, [])]

    groups = language_scores(results)

    assert list(groups) == ["es", "de"]
    assert (groups["es"].mrr, groups["es"].passed) == (0.5, 1)
    assert (groups["de"].negatives, groups["de"].negative_false_positives) == (1, 0)
