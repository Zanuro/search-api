"""Scores of one model (pure): per dataset and floor, and the floor it gets on the golden set.

D-036 tuned the 0.67 semantic floor for bge-small; other models put unrelated passages at other
similarities. Each model is swept over `SWEEP_FLOORS` on the tuning (golden) set and the other
datasets are reported at that floor and at 0.67, never tuned on.
"""

import math
from collections.abc import Sequence
from statistics import median

from pydantic import BaseModel

from evals.embeddings.adapters import EmbeddingTimings
from evals.metrics import QueryResult, summarize
from search_api.search.ranker import SEMANTIC_FLOOR

SWEEP_FLOORS: tuple[float, ...] = tuple(
    sorted({round(0.3 + 0.05 * step, 2) for step in range(13)} | {SEMANTIC_FLOOR})
)


class ChannelScores(BaseModel):
    """`evals.metrics.summarize` plus the negative queries that returned anything."""

    recall_at_5: float | None
    mrr: float | None
    client_top_1: float | None
    passed: int
    queries: int
    negatives: int
    negative_false_positives: int


class DatasetScore(BaseModel):
    """One dataset at one floor: the full pipeline, and the semantic channel on its own."""

    dataset: str
    floor: float
    hybrid: ChannelScores
    semantic: ChannelScores
    # The multilingual set only: the full pipeline per query language.
    languages: dict[str, ChannelScores] = {}


def channel_scores(results: Sequence[QueryResult]) -> ChannelScores:
    summary = summarize(results)
    negatives = [result for result in results if result.reciprocal_rank is None]
    return ChannelScores(
        recall_at_5=summary.document_recall_at_5,
        mrr=summary.mrr,
        client_top_1=summary.client_top_1,
        passed=summary.queries_passed,
        queries=summary.queries,
        negatives=len(negatives),
        negative_false_positives=sum(not result.passed for result in negatives),
    )


def language_scores(results: Sequence[QueryResult]) -> dict[str, ChannelScores]:
    """Scores per language of the multilingual set, whose query ids start `<language>-`."""
    groups: dict[str, list[QueryResult]] = {}
    for result in results:
        groups.setdefault(result.id.split("-", 1)[0], []).append(result)
    return {language: channel_scores(group) for language, group in groups.items()}


def best_floor(points: Sequence[DatasetScore]) -> float:
    """Most passing queries, then fewest false positives, then best MRR, then best recall@5.

    Equal floors form a plateau; its middle leaves margin on both sides, and an even plateau
    leans to the higher floor, which keeps unseen negative queries empty.
    """
    if not points:
        raise ValueError("no floor was scored")
    best = max(_objective(point) for point in points)
    plateau = sorted(point.floor for point in points if _objective(point) == best)
    return plateau[len(plateau) // 2]


def _objective(point: DatasetScore) -> tuple[int, int, float, float]:
    scores = point.hybrid
    return (
        scores.passed,
        -scores.negative_false_positives,
        round(scores.mrr or 0.0, 6),
        round(scores.recall_at_5 or 0.0, 6),
    )


class Latency(BaseModel):
    query_ms_median: float
    query_ms_p95: float
    chunk_ms: float


def latency(timings: EmbeddingTimings) -> Latency:
    """Median and nearest-rank p95 of uncached query embeddings; mean ingest time per chunk."""
    ordered = sorted(timings.query_seconds)
    p95 = ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)] if ordered else 0.0
    return Latency(
        query_ms_median=median(ordered) * 1000 if ordered else 0.0,
        query_ms_p95=p95 * 1000,
        chunk_ms=timings.passage_seconds / timings.chunks * 1000 if timings.chunks else 0.0,
    )
