"""Runs the golden queries: seed the dataset through the API, then `GET /search` each query and
score its hits by fixture key (`metrics.evaluate_query`)."""

from typing import Final
from uuid import UUID

import httpx
from pydantic import TypeAdapter, ValidationError

from evals.golden import EvalDataset, EvalError, GoldenQuery
from evals.metrics import QueryResult, evaluate_query
from search_api.domain.search import LIMIT_MAX, ClientHit, SearchHit
from search_api.seed import SeedError, seed

_HITS: Final = TypeAdapter(list[SearchHit])


# Fixture key of every seeded client and document, by result type and database id.
type FixtureKeys = dict[tuple[str, UUID], str]


async def run_eval(
    api: httpx.AsyncClient,
    dataset: EvalDataset,
    *,
    with_tags: bool = False,
    keyword_only: bool = False,
) -> list[QueryResult]:
    """Seeds `dataset` into an empty database behind `api`, then scores every query in order.

    Raises EvalError when the database already holds a golden client or the API fails.
    """
    keys = await seed_fixtures(api, dataset, with_tags=with_tags)
    return await score_queries(api, dataset, keys, keyword_only=keyword_only)


async def score_queries(
    api: httpx.AsyncClient, dataset: EvalDataset, keys: FixtureKeys, *, keyword_only: bool = False
) -> list[QueryResult]:
    """Every query of `dataset` through `GET /search`, scored by fixture key, in order."""
    results = []
    for query in dataset.queries:
        hits = await _search(api, query, keyword_only=keyword_only)
        try:
            ranked = [keys[hit.type, _hit_id(hit)] for hit in hits]
        except KeyError:
            raise EvalError(f"query {query.id}: unknown result") from None
        if len(set(ranked)) != len(ranked):
            raise EvalError(f"query {query.id}: duplicate result")
        results.append(evaluate_query(query, ranked))
    return results


async def seed_fixtures(
    api: httpx.AsyncClient, dataset: EvalDataset, *, with_tags: bool = False
) -> FixtureKeys:
    """Seeds `dataset` into an empty database behind `api`. Raises EvalError as `run_eval`."""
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


async def _search(
    api: httpx.AsyncClient, query: GoldenQuery, *, keyword_only: bool
) -> list[SearchHit]:
    params: dict[str, str | int] = {"q": query.q, "limit": LIMIT_MAX}
    if keyword_only:
        params["mode"] = "keyword"
    try:
        response = await api.get("/search", params=params)
    except httpx.TransportError as exc:
        raise EvalError(f"query {query.id}: cannot reach the API: {exc}") from exc
    if response.headers.get("X-Search-Degraded"):
        raise EvalError(f"query {query.id}: degraded search, retry when the model is available")
    if response.status_code != httpx.codes.OK:
        raise EvalError(f"query {query.id}: {response.status_code} {response.reason_phrase}")
    try:
        return _HITS.validate_json(response.content)
    except ValidationError as exc:
        raise EvalError(f"query {query.id}: unexpected response body") from exc


def _hit_id(hit: SearchHit) -> UUID:
    return hit.client.id if isinstance(hit, ClientHit) else hit.document.id
