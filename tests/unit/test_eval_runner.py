"""The eval seeds the golden data through the API, runs every query through `GET /search` and
scores the hits by fixture key. Unit lane: the app over in-memory adapters; API failures are
faked with `httpx.MockTransport`."""

from collections.abc import AsyncIterator

import httpx
import pytest

from search_api.config import Settings
from search_api.evals.golden import EvalError, load_eval_dataset
from search_api.evals.runner import run_eval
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


def _api_failing_search(search: httpx.Response | Exception) -> httpx.AsyncClient:
    """Creates every fixture (201), then answers `/search` with `search`."""
    count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal count
        if request.url.path == "/search":
            if isinstance(search, Exception):
                raise search
            return search
        count += 1
        return httpx.Response(201, json={"id": f"00000000-0000-0000-0000-{count:012d}"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")


@pytest.mark.parametrize(
    ("search", "reason"),
    [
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
    count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal count
        assert request.method == "POST"
        count += 1
        body = {"id": f"00000000-0000-0000-0000-{count:012d}"}
        if request.url.path.endswith("/documents"):
            body.update(summary_source="llm", tags=[] if count == 2 else ["record"])
        return httpx.Response(201, json=body)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://test"
    ) as api:
        with pytest.raises(EvalError, match="17/18 documents with LLM tags"):
            await run_eval(api, DATASET, with_tags=True)
