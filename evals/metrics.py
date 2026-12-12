"""Eval metrics (pure): ranked fixture keys of one query → checks, recall@5, reciprocal rank.

A rank is the 1-based position in the one mixed list of clients and documents `GET /search`
returns, not within one type (D-034).
"""

from collections.abc import Callable, Sequence

from pydantic import BaseModel, computed_field

from evals.golden import KEYED_EXPECTATIONS, ExpectationName, GoldenQuery, QueryKind

RECALL_K = 5
# Results kept per query in the report.
TOP_KEPT = 10


class ExpectationCheck(BaseModel):
    name: ExpectationName
    expected: list[str]
    passed: bool


class QueryResult(BaseModel):
    id: str
    q: str
    kind: QueryKind
    top: list[str]
    ranks: dict[str, int | None]
    checks: list[ExpectationCheck]
    precision_at_5: float | None = None
    recall_at_5: float | None
    reciprocal_rank: float | None

    @computed_field
    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)


class EvalSummary(BaseModel):
    queries: int
    queries_passed: int
    document_recall_at_5: float | None
    mrr: float | None
    client_top_1: float | None
    # Reports before dataset v2 omitted the denominators.
    client_queries: int | None = None
    document_queries: int | None = None
    ranked_queries: int | None = None
    empty_queries: int | None = None
    exhaustive_queries: int = 0
    precision_at_5: float | None = None
    exhaustive_recall_at_5: float | None = None
    empty_accuracy: float | None = None


def recall_at_k(ranked: Sequence[str], relevant: Sequence[str], k: int) -> float:
    """Share of the relevant keys that appear in the first `k` results."""
    if not relevant:
        raise ValueError("recall needs at least one relevant key")
    found = set(ranked[:k]) & set(relevant)
    return len(found) / len(set(relevant))


def reciprocal_rank(ranked: Sequence[str], relevant: Sequence[str]) -> float:
    """1 / rank of the first relevant result; 0 when none was returned."""
    if not relevant:
        raise ValueError("reciprocal rank needs at least one relevant key")
    wanted = set(relevant)
    return next((1 / rank for rank, key in enumerate(ranked, 1) if key in wanted), 0.0)


def _top_matches(ranked: Sequence[str], expected: Sequence[str]) -> bool:
    return set(ranked[: len(expected)]) == set(expected)


def _any_within(k: int) -> Callable[[Sequence[str], Sequence[str]], bool]:
    return lambda ranked, expected: bool(set(ranked[:k]) & set(expected))


def _all_within_3(ranked: Sequence[str], expected: Sequence[str]) -> bool:
    return set(expected) <= set(ranked[:3])


_CHECKS: dict[ExpectationName, Callable[[Sequence[str], Sequence[str]], bool]] = {
    "expect_top": _top_matches,
    "expect_any_top3": _any_within(3),
    "expect_any_top5": _any_within(5),
    "expect_top3_include": _all_within_3,
}


def evaluate_query(query: GoldenQuery, ranked: Sequence[str]) -> QueryResult:
    """Every expectation of `query` checked against its ranked result keys, plus its metrics."""
    precision = None
    if query.expect_empty:
        checks = [ExpectationCheck(name="expect_empty", expected=[], passed=not ranked)]
    else:
        checks = [
            ExpectationCheck(name=name, expected=keys, passed=_CHECKS[name](ranked, keys))
            for name in KEYED_EXPECTATIONS
            if name != "expect_exact_top5" and (keys := query.expected(name))
        ]
    if query.expect_exact_top5:
        shown = ranked[:RECALL_K]
        accepted = set(query.expect_exact_top5 + query.allow_top5)
        precision = len(set(shown) & accepted) / len(shown) if shown else 0.0
        checks.append(
            ExpectationCheck(
                name="expect_exact_top5",
                expected=query.expect_exact_top5,
                passed=precision == 1 and set(query.expect_exact_top5) <= set(shown),
            )
        )
    relevant = query.relevant
    return QueryResult(
        id=query.id,
        q=query.q,
        kind=query.kind,
        top=list(ranked[:TOP_KEPT]),
        precision_at_5=precision,
        ranks={key: _rank(ranked, key) for key in relevant},
        checks=checks,
        recall_at_5=recall_at_k(ranked, relevant, RECALL_K) if relevant else None,
        reciprocal_rank=reciprocal_rank(ranked, relevant) if relevant else None,
    )


def summarize(results: Sequence[QueryResult]) -> EvalSummary:
    """Document recall@5 (document queries), MRR (every query with expected keys), client top-1
    (client queries: the first result is an expected client). None when no query counts."""
    documents = [
        r.recall_at_5 for r in results if r.kind == "document" and r.recall_at_5 is not None
    ]
    ranked = [r.reciprocal_rank for r in results if r.reciprocal_rank is not None]
    clients = [
        float(r.reciprocal_rank == 1.0)
        for r in results
        if r.kind == "client" and r.reciprocal_rank is not None
    ]
    empty = [float(r.passed) for r in results if r.reciprocal_rank is None]
    precisions = [r.precision_at_5 for r in results if r.precision_at_5 is not None]
    recalls = [
        r.recall_at_5 for r in results if r.precision_at_5 is not None and r.recall_at_5 is not None
    ]
    return EvalSummary(
        exhaustive_queries=len(precisions),
        precision_at_5=_mean(precisions),
        exhaustive_recall_at_5=_mean(recalls),
        queries=len(results),
        queries_passed=sum(result.passed for result in results),
        document_recall_at_5=_mean(documents),
        mrr=_mean(ranked),
        client_top_1=_mean(clients),
        client_queries=len(clients),
        document_queries=len(documents),
        ranked_queries=len(ranked),
        empty_queries=len(empty),
        empty_accuracy=_mean(empty),
    )


def _rank(ranked: Sequence[str], key: str) -> int | None:
    return ranked.index(key) + 1 if key in ranked else None


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None
