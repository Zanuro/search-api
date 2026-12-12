"""The eval seeds the golden data through the API, runs every query through `GET /search` and
scores the hits by fixture key. Unit lane: the app over in-memory adapters; API failures are
faked with `httpx.MockTransport`."""

from collections.abc import AsyncIterator

import httpx
import pytest

from evals.golden import EvalError, load_eval_dataset
from evals.runner import run_eval, score_queries, seed_fixtures
from search_api.config import Settings
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET
from search_api.summaries import SummaryResult
from search_api.summaries.fake import FakeSummarizer
from tests.unit.wiring import make_app

DATASET = load_eval_dataset(DEFAULT_DATASET)


@pytest.fixture
async def api() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=build_app(Settings(use_fakes=True)))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_every_golden_query_is_scored_by_fixture_key(api):
    results = await run_eval(api, DATASET)

    assert [result.id for result in results] == [query.id for query in DATASET.queries]
    brief = next(result for result in results if result.id == "brief-client")
    assert brief.top[0] == "john_doe"
    assert brief.passed
    rossi = next(result for result in results if result.id == "mixed-name-and-docs")
    assert rossi.top == ["sofia_rossi", "sr_inheritance"]


async def test_a_database_that_already_holds_the_golden_clients_is_refused(api):
    await run_eval(api, DATASET)

    with pytest.raises(EvalError, match="not empty"):
        await run_eval(api, DATASET)


async def test_one_seed_can_be_scored_repeatedly(api):
    # The embedding benchmark seeds once per database and scores every semantic floor over it.
    keys = await seed_fixtures(api, DATASET)

    first = await score_queries(api, DATASET, keys)
    again = await score_queries(api, DATASET, keys)

    assert len(keys) == len(DATASET.clients) + len(DATASET.documents)
    assert first == again
    assert [result.id for result in first] == [query.id for query in DATASET.queries]


def _api_failing_search(search: httpx.Response | Exception) -> httpx.AsyncClient:
    """Creates every fixture (201), then answers `/search` with `search`."""
    transport = httpx.ASGITransport(app=make_app())

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/search":
            if isinstance(search, Exception):
                raise search
            return search
        return await transport.handle_async_request(request)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")


@pytest.mark.parametrize(
    ("search", "reason"),
    [
        (
            httpx.Response(200, json=[], headers={"X-Search-Degraded": "semantic"}),
            "brief-client: degraded search",
        ),
        (httpx.Response(503, json={"title": "Database unavailable"}), "brief-client: 503"),
        (httpx.Response(200, json=[{"type": "client"}]), "brief-client: unexpected response"),
        (httpx.ConnectError("refused"), "brief-client: cannot reach the API"),
    ],
)
async def test_a_failing_search_stops_the_eval_naming_the_query(search, reason):
    async with _api_failing_search(search) as api:
        with pytest.raises(EvalError, match=reason):
            await run_eval(api, DATASET)


async def test_a_seed_failure_stops_the_eval():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"title": "Internal Server Error"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://t"
    ) as api:
        with pytest.raises(EvalError, match="seed failed: client john_doe: 500"):
            await run_eval(api, DATASET)


async def test_tag_comparison_refuses_an_extractive_fallback(api):
    with pytest.raises(EvalError, match="0/18 documents with LLM tags"):
        await run_eval(api, DATASET, with_tags=True)


@pytest.mark.parametrize("with_tags", [True, False])
async def test_full_tag_coverage_is_only_valid_when_requested(with_tags):
    fake = FakeSummarizer(SummaryResult(summary="A record.", source="llm", tags=["record"]))
    transport = httpx.ASGITransport(app=make_app(summarizer=fake))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        if with_tags:
            assert len(await run_eval(api, DATASET, with_tags=True)) == len(DATASET.queries)
        else:
            with pytest.raises(EvalError, match="18/18 documents with LLM tags"):
                await run_eval(api, DATASET)


async def test_one_missing_tag_set_stops_the_comparison_before_search():
    class OneMissingTagSet:
        async def summarize(self, content: str) -> SummaryResult:
            tags = [] if content == DATASET.documents[0].content else ["record"]
            return SummaryResult(summary="A record.", source="llm", tags=tags)

    async def reject_search(request: httpx.Request) -> None:
        assert request.url.path != "/search"

    transport = httpx.ASGITransport(app=make_app(summarizer=OneMissingTagSet()))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", event_hooks={"request": [reject_search]}
    ) as api:
        with pytest.raises(EvalError, match="17/18 documents with LLM tags"):
            await run_eval(api, DATASET, with_tags=True)


async def test_eval_stops_at_existing_client_without_repairing_or_continuing(api):
    first, second = DATASET.clients[:2]
    owner = (await api.post("/clients", json=first.model_dump())).json()

    with pytest.raises(EvalError, match="not empty"):
        await run_eval(api, DATASET)

    assert (await api.get(f"/clients/{owner['id']}/documents")).json() == []
    assert (await api.post("/clients", json=second.model_dump())).status_code == 201


@pytest.mark.parametrize("defect", ["unknown", "duplicate"])
async def test_invalid_result_lists_cannot_receive_credit(defect):
    transport = httpx.ASGITransport(app=make_app())

    async def handler(request):
        result = await transport.handle_async_request(request)
        if request.url.path != "/search":
            return result
        await result.aread()
        hits = result.json()
        if defect == "duplicate":
            hits.append(hits[0])
        else:
            hits[0]["client"]["id"] = "bda1bbaa-cf90-497c-979e-ff86047ab555"
        return httpx.Response(200, json=hits)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://test"
    ) as api:
        with pytest.raises(EvalError, match=f"brief-client: {defect}"):
            await run_eval(api, DATASET.model_copy(update={"queries": DATASET.queries[:1]}))


async def test_keyword_benchmark_switches_only_the_search_requests(api):
    observed = []

    async def record(request):
        observed.append((request.url.path, request.url.params.get("mode")))

    api.event_hooks["request"].append(record)
    results = await run_eval(api, DATASET, keyword_only=True)
    assert len(results) == len(DATASET.queries)
    assert [mode for path, mode in observed if path == "/search"] == ["keyword"] * len(results)
    assert all(mode is None for path, mode in observed if path != "/search")
