"""Runs the golden queries: seed the dataset through the API, then `GET /search` each query and
score its hits by fixture key (`metrics.evaluate_query`)."""

from typing import Final
from uuid import UUID

import httpx
from pydantic import TypeAdapter, ValidationError

from search_api.domain.search import LIMIT_MAX, ClientHit, SearchHit
from search_api.evals.golden import EvalDataset, EvalError, GoldenQuery
from search_api.evals.metrics import QueryResult, evaluate_query
from search_api.seed import SeedError, seed

_HITS: Final = TypeAdapter(list[SearchHit])


async def run_eval(
    api: httpx.AsyncClient, dataset: EvalDataset, *, with_tags: bool = False
) -> list[QueryResult]:
    """Seeds `dataset` into an empty database behind `api`, then scores every query in order.

    Raises EvalError when the database already holds a golden client or the API fails.
    """
    keys = await _seed(api, dataset, with_tags)
    results = []
    for query in dataset.queries:
        hits = await _search(api, query)
        try:
            ranked = [keys[hit.type, _hit_id(hit)] for hit in hits]
        except KeyError:
            raise EvalError(f"query {query.id}: unknown result") from None
        if len(set(ranked)) != len(ranked):
            raise EvalError(f"query {query.id}: duplicate result")
        results.append(evaluate_query(query, ranked))
    return results


async def _seed(
    api: httpx.AsyncClient, dataset: EvalDataset, with_tags: bool
) -> dict[tuple[str, UUID], str]:
    """Fixture key of every seeded client and document, by database id."""
    try:
        report = await seed(api, dataset, require_fresh=True)
    except SeedError as exc:
        raise EvalError(f"seed failed: {exc}") from exc
    tagged = sum(item.has_llm_tags for item in report.documents)
    total = len(dataset.documents)
    if tagged != (total if with_tags else 0):
        raise EvalError(f"unexpected coverage: {tagged}/{total} documents with LLM tags")
    print(f"{tagged}/{total} documents with LLM tags")
    return {
        **{("client", item.id): item.key for item in report.clients},
        **{("document", item.id): item.key for item in report.documents},
    }


async def _search(api: httpx.AsyncClient, query: GoldenQuery) -> list[SearchHit]:
    try:
        response = await api.get("/search", params={"q": query.q, "limit": LIMIT_MAX})
    except httpx.TransportError as exc:
        raise EvalError(f"query {query.id}: cannot reach the API: {exc}") from exc
    if response.status_code != httpx.codes.OK:
        raise EvalError(f"query {query.id}: {response.status_code} {response.reason_phrase}")
    try:
        return _HITS.validate_json(response.content)
    except ValidationError as exc:
        raise EvalError(f"query {query.id}: unexpected response body") from exc


def _hit_id(hit: SearchHit) -> UUID:
    return hit.client.id if isinstance(hit, ClientHit) else hit.document.id
