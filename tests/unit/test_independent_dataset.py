"""Keep the first blind evaluation separate from the fixtures used for tuning."""

from evals.golden import load_eval_dataset
from search_api.seed import DEFAULT_DATASET


def test_independent_portfolio_has_no_shared_cases_or_records():
    folder = DEFAULT_DATASET.parent
    fresh = load_eval_dataset(folder / "search_independent.json")
    assert len(fresh.clients) >= 8 and len(fresh.documents) >= 16
    assert {q.kind for q in fresh.queries} == {"client", "document", "any"}
    assert all(q.expect_empty or q.expect_exact_top5 for q in fresh.queries)
    queries = {q.q.casefold() for q in fresh.queries}
    assert len(queries) == len(fresh.queries)
    for name in ("golden", "extended", "heldout", "relevance", "multilingual"):
        previous = load_eval_dataset(folder / f"search_{name}.json")
        assert queries.isdisjoint(q.q.casefold() for q in previous.queries)
        assert {c.email for c in fresh.clients}.isdisjoint(c.email for c in previous.clients)
        assert {d.content for d in fresh.documents}.isdisjoint(
            d.content for d in previous.documents
        )
