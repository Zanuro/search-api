"""GET /search runs its three channels at once (D-066): the client lookup, the keyword lookup
and embed-then-nearest. Each channel here is a scripted Fake that waits at a gate until every
channel is in flight, then returns in a given order, so a search that runs them one after
another fails the test instead of hanging."""

import asyncio
from collections.abc import AsyncIterator, Sequence
from itertools import permutations
from uuid import UUID

import httpx
import psycopg
import pytest
from fastapi import FastAPI

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.domain.errors import DatabaseUnavailable
from search_api.domain.search import ClientCandidate, DocumentCandidate, QueryExpansion
from search_api.embeddings import Vector
from search_api.embeddings.fake import FakeEmbedder
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from tests.unit.test_search_api import JOHN, OutageEmbedder, add_document, found, matched
from tests.unit.wiring import make_app

# The order the search ran its channels in before D-066.
SEQUENTIAL = ("clients", "documents", "semantic")
WAIT_S = 1.0

QUERY = "NevisWealth"
MEMO = {"title": "NevisWealth onboarding memo", "content": "Welcome pack for new advisors."}
PLAN = {"title": "Succession plan", "content": "Who takes over the family office."}
PLAN_PASSAGE = f"{PLAN['title']}\n{PLAN['content']}"  # the chunk the embedder sees (D-018)


class Gate:
    """Open until `expect` arms it. Armed, a channel waits (at most WAIT_S) until all of
    `order` are in flight and it is its turn to return; `fail` makes a channel raise when its
    turn comes and `block` makes one wait until it is cancelled."""

    def __init__(self) -> None:
        self.order: Sequence[str] = ()
        self.fail: dict[str, Exception] = {}
        self.block: set[str] = set()
        self.started: list[str] = []
        self.returned: list[str] = []
        self.cancelled: list[str] = []
        self._changed = asyncio.Condition()

    def expect(
        self,
        order: Sequence[str],
        fail: dict[str, Exception] | None = None,
        block: Sequence[str] = (),
    ) -> None:
        self.order, self.fail, self.block = order, fail or {}, set(block)
        self.started, self.returned, self.cancelled = [], [], []

    async def pass_through(self, channel: str) -> None:
        if not self.order:
            return
        if channel not in self.order:
            raise AssertionError(f"this search must not query the {channel} channel")
        async with self._changed:
            self.started.append(channel)
            self._changed.notify_all()
            if channel in self.block:
                await self._wait_until_cancelled(channel)
            await self._wait_for_turn(channel)
            self.returned.append(channel)
            self._changed.notify_all()
        if channel in self.fail:
            raise self.fail[channel]

    async def _wait_for_turn(self, channel: str) -> None:
        def my_turn() -> bool:
            in_flight = all(other in self.started for other in self.order)
            return in_flight and self.order[len(self.returned)] == channel

        try:
            async with asyncio.timeout(WAIT_S):
                await self._changed.wait_for(my_turn)
        except TimeoutError:
            # AssertionError, not TimeoutError: nothing in the service may mistake it for its own.
            waiting = f"started {self.started}, returned {self.returned}"
            raise AssertionError(f"{channel} waited for the other channels: {waiting}") from None

    async def _wait_until_cancelled(self, channel: str) -> None:
        try:
            await self._changed.wait_for(lambda: False)
        except asyncio.CancelledError:
            self.cancelled.append(channel)
            raise


class GatedClients(InMemoryClientCandidates):
    def __init__(self, clients: InMemoryClientRepository, gate: Gate) -> None:
        super().__init__(clients)
        self.gate = gate

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        await self.gate.pass_through("clients")
        return await super().find(query, limit)


class GatedDocuments(InMemoryDocumentCandidates):
    def __init__(self, documents: InMemoryDocumentRepository, gate: Gate) -> None:
        super().__init__(documents)
        self.gate = gate

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        await self.gate.pass_through("documents")
        return await super().find(query, limit, expansions, owners=owners)

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        # The semantic channel's database call, after the query was embedded.
        await self.gate.pass_through("semantic")
        return await super().nearest(vector, limit, owners=owners, years=years)


@pytest.fixture
def gate() -> Gate:
    return Gate()


@pytest.fixture
def store() -> InMemoryClientRepository:
    return InMemoryClientRepository()


@pytest.fixture
def clients(store, gate) -> GatedClients:
    return GatedClients(store, gate)


@pytest.fixture
def documents(store, gate) -> GatedDocuments:
    return GatedDocuments(store.documents, gate)


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder({QUERY: 2, PLAN_PASSAGE: 2})  # the plan is close in meaning


@pytest.fixture
def app(store, clients, documents, embedder) -> FastAPI:
    return make_app(
        store,
        store.documents,
        client_candidates=clients,
        document_candidates=documents,
        embedder=embedder,
    )


@pytest.fixture
async def api(app) -> AsyncIterator[httpx.AsyncClient]:
    """Raises what the app raised, so a channel stuck at its gate shows why."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


@pytest.fixture
async def answers(app) -> AsyncIterator[httpx.AsyncClient]:
    """Returns the 500 the app answered; the server re-raises after answering, to log it."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def scripted(api, clients, documents) -> dict[str, dict]:
    """John matches by email, the memo by keyword (weakly), the plan only by meaning."""
    john = (await api.post("/clients", json=JOHN)).json()
    memo = await add_document(api, john, MEMO)
    plan = await add_document(api, john, PLAN)
    clients.script(QUERY, matched(john, "substring", "email"))
    documents.script(QUERY, found(memo, "title", terms=(QUERY,)))
    return {"john": john, "memo": memo, "plan": plan}


def hit_ids(response: httpx.Response) -> list[tuple[str, str]]:
    return [(hit["type"], hit.get("client", hit.get("document"))["id"]) for hit in response.json()]


@pytest.mark.parametrize("order", list(permutations(SEQUENTIAL)), ids="-".join)
async def test_channels_run_at_once_and_any_return_order_ranks_like_the_sequential_one(
    api, gate, scripted, order
):
    gate.expect(SEQUENTIAL)
    sequential = await api.get("/search", params={"q": QUERY})
    gate.expect(order)
    response = await api.get("/search", params={"q": QUERY})

    assert response.status_code == sequential.status_code == 200
    assert response.json() == sequential.json()
    assert response.headers.get("X-Next-Cursor") == sequential.headers.get("X-Next-Cursor")
    assert hit_ids(response) == [
        ("client", scripted["john"]["id"]),
        ("document", scripted["plan"]["id"]),
        ("document", scripted["memo"]["id"]),
    ]
    assert gate.returned == list(order)


@pytest.mark.parametrize(
    ("error", "status"),
    [(DatabaseUnavailable(), 503), (psycopg.errors.UndefinedColumn("search_tsv"), 500)],
    ids=["connection-lost", "database-bug"],
)
@pytest.mark.parametrize("failing", SEQUENTIAL)
async def test_a_failing_channel_cancels_the_others_and_keeps_its_status(
    answers, gate, scripted, failing, error, status
):
    others = [channel for channel in SEQUENTIAL if channel != failing]
    gate.expect((failing, *others), fail={failing: error}, block=others)

    response = await answers.get("/search", params={"q": QUERY})

    assert response.status_code == status  # D-058: an outage is retryable, a bug is not
    assert response.headers["content-type"] == "application/problem+json"
    assert "X-Search-Degraded" not in response.headers
    # Nothing keeps running (or holding a pooled connection) after the answer.
    assert sorted(gate.cancelled) == sorted(others)


@pytest.mark.parametrize("embedder", [OutageEmbedder({PLAN_PASSAGE: 2}, down=True)])
async def test_a_model_failure_alongside_the_lookups_still_degrades_to_keywords(
    api, gate, scripted, embedder
):
    gate.expect(("documents", "clients"))

    response = await api.get("/search", params={"q": QUERY})

    assert response.status_code == 200
    assert response.headers["X-Search-Degraded"] == "semantic"  # D-065
    assert hit_ids(response) == [
        ("client", scripted["john"]["id"]),
        ("document", scripted["memo"]["id"]),
    ]


@pytest.mark.parametrize("embedder", [OutageEmbedder(down=True)])
async def test_client_search_queries_neither_documents_nor_the_model(api, gate, scripted, embedder):
    gate.expect(("clients",))

    response = await api.get("/search", params={"q": QUERY, "type": "client"})

    assert response.status_code == 200
    assert hit_ids(response) == [("client", scripted["john"]["id"])]
    assert gate.started == ["clients"]
    assert "X-Search-Degraded" not in response.headers  # the model was never asked
