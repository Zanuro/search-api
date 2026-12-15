"""GET /search over scripted candidates: the HTTP layer, ranking, fusion and the type/limit
filters; `q`/`type`/`limit` validation and odd input. Which clients and documents a query
matches is Postgres-only (`tests/db`, D-063): here each test scripts the candidates the channels
return, as Postgres would match them.
"""

from collections.abc import AsyncIterator, Sequence
from uuid import UUID

import httpx
import pytest

from search_api.clients.in_memory import InMemoryClientRepository
from search_api.domain.clients import Client
from search_api.domain.documents import Document
from search_api.domain.errors import DatabaseUnavailable, EmbeddingUnavailable
from search_api.domain.search import (
    ClientCandidate,
    ClientField,
    DocumentCandidate,
    DocumentField,
    MatchTier,
    QueryExpansion,
)
from search_api.embeddings import Vector
from search_api.embeddings.fake import FakeEmbedder
from search_api.search.in_memory import InMemoryClientCandidates
from search_api.search.in_memory_documents import InMemoryDocumentCandidates
from tests.contracts.client_candidates import candidate as client_candidate
from tests.contracts.document_candidates import candidate as document_candidate
from tests.unit.wiring import make_app

JOHN = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@neviswealth.com",
    "description": "Senior partner at Nevis Wealth.",
}
JANE = {"first_name": "Jane", "last_name": "Doe", "email": "jane.d@outlook.com"}
SOFIA = {
    "first_name": "Sofia",
    "last_name": "Rossi",
    "email": "sofia.rossi@rossiwines.it",
    "description": "Inherited a vineyard business.",
}
INVALID_REQUEST = {
    "type": "about:blank",
    "title": "Invalid request",
    "status": 422,
    "detail": "The request has invalid or missing fields.",
}


class RecordingDocumentCandidates(InMemoryDocumentCandidates):
    """The scripted Fake, also keeping the concept-map expansions the service passed."""

    expansions: list[QueryExpansion]

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        self.expansions = list(expansions)
        return await super().find(query, limit, expansions, owners=owners)


@pytest.fixture
def store() -> InMemoryClientRepository:
    return InMemoryClientRepository()


@pytest.fixture
def client_channel(store: InMemoryClientRepository) -> InMemoryClientCandidates:
    return InMemoryClientCandidates(store)


@pytest.fixture
def document_channel(store: InMemoryClientRepository) -> RecordingDocumentCandidates:
    return RecordingDocumentCandidates(store.documents)


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
async def api(
    store, client_channel, document_channel, embedder
) -> AsyncIterator[httpx.AsyncClient]:
    app = make_app(
        store,
        store.documents,
        client_candidates=client_channel,
        document_candidates=document_channel,
        embedder=embedder,
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


def matched(body: dict, tier: MatchTier, *fields: ClientField) -> ClientCandidate:
    """The candidate Postgres would return for a client created through the API."""
    return client_candidate(Client.model_validate(body), tier, *fields)


def found(
    body: dict, *fields: DocumentField, terms: tuple[str, ...], highlight: str = ""
) -> DocumentCandidate:
    """The keyword candidate Postgres would return for a document created through the API."""
    candidate = document_candidate(Document.model_validate(body), 0.1, *fields, terms=terms)
    return candidate.model_copy(update={"highlight": highlight or candidate.highlight})


@pytest.fixture
async def seeded(api) -> dict[str, dict]:
    created = {}
    for key, payload in {"john": JOHN, "jane": JANE, "sofia": SOFIA}.items():
        created[key] = (await api.post("/clients", json=payload)).json()
    return created


async def test_brief_example_neviswealth_lists_john_doe_with_the_email_as_evidence(
    api, client_channel, seeded
):
    client_channel.script("NevisWealth", matched(seeded["john"], "substring", "email"))

    response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == 200
    [hit] = response.json()
    assert hit["type"] == "client"
    assert hit["client"] == seeded["john"]
    assert hit["matched_fields"] == ["email"]
    assert hit["matched_terms"] == ["NevisWealth"]
    assert hit["score"] == 0.8  # the substring band (D-006)


async def test_client_without_description_is_returned_with_an_empty_string(
    api, client_channel, seeded
):
    client_channel.script("jane.d@outlook.com", matched(seeded["jane"], "exact", "email"))

    response = await api.get("/search", params={"q": "jane.d@outlook.com", "type": "client"})

    [hit] = response.json()
    assert hit["client"]["description"] == ""


async def test_query_is_trimmed_before_matching_and_echoed_as_typed(api, client_channel, seeded):
    client_channel.script("VINEYARD", matched(seeded["sofia"], "description", "description"))

    response = await api.get("/search", params={"q": "  VINEYARD \t"})

    assert [hit["client"]["id"] for hit in response.json()] == [seeded["sofia"]["id"]]
    assert response.json()[0]["matched_terms"] == ["VINEYARD"]


async def test_name_matches_rank_above_description_matches(api, client_channel, seeded):
    ann = await api.post(
        "/clients",
        json={
            "first_name": "Ann",
            "last_name": "Lee",
            "email": "ann@example.com",
            "description": "Neighbour of the Doe family.",
        },
    )
    client_channel.script(
        "doe",
        matched(ann.json(), "description", "description"),
        matched(seeded["john"], "substring", "last_name", "email"),
        matched(seeded["jane"], "substring", "last_name"),
    )

    hits = (await api.get("/search", params={"q": "doe"})).json()

    assert [hit["client"]["first_name"] for hit in hits] == ["Jane", "John", "Ann"]
    assert hits[-1]["matched_fields"] == ["description"]
    assert hits[0]["score"] > hits[-1]["score"]


async def test_a_query_without_candidates_returns_an_empty_list(api, seeded):
    response = await api.get("/search", params={"q": "quantum chromodynamics"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({}, "Field required"),
        ({"q": ""}, "Must not be blank"),
        ({"q": "   \t "}, "Must not be blank"),
        ({"q": "\x00\x07"}, "Must not be blank"),
        ({"q": "x" * 201}, "Must be at most 200 characters after trimming"),
    ],
    ids=["missing", "empty", "blank", "control-characters-only", "too-long"],
)
async def test_missing_blank_or_overlong_query_is_a_422_problem(api, params, message):
    response = await api.get("/search", params=params)

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {**INVALID_REQUEST, "errors": [{"field": "q", "message": message}]}


async def test_length_is_counted_after_trimming_and_collapsing(api, seeded):
    padded = "  " + "x " * 100 + "  "  # 204 characters typed, 199 after collapsing

    response = await api.get("/search", params={"q": padded})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "query",
    [
        "'",
        '"',
        "%",
        "_",
        "%%",
        "\\",
        "@",
        ".",
        "😀",
        "' OR '1'='1",
        "'; DROP TABLE clients; --",
        "\x00%",
        "doe\x00",
        "*",
        "a:b & !c | d",
    ],
)
async def test_odd_input_never_fails(api, seeded, query):
    # That it never matches everything is a matching property: tests/db/test_search_api.py.
    response = await api.get("/search", params={"q": query})

    assert response.status_code == 200


CAP_TABLE = {
    "title": "Angel investment cap table",
    "content": "Capitalization table of a seed-stage fintech startup. " + "Filler words. " * 40,
}
INHERITANCE = {
    "title": "Certificate of inheritance",
    "content": "Notarial certificate confirming that Sofia Rossi inherited the vineyard land.",
}


async def add_document(api, client: dict, document: dict) -> dict:
    response = await api.post(f"/clients/{client['id']}/documents", json=document)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
async def filed(api, seeded) -> dict[str, dict]:
    return {
        "cap_table": await add_document(api, seeded["john"], CAP_TABLE),
        "inheritance": await add_document(api, seeded["sofia"], INHERITANCE),
    }


async def test_a_document_hit_shows_the_channel_snippet_and_its_fields_in_display_order(
    api, document_channel, filed
):
    snippet = "Angel investment <mark>cap</mark> <mark>table</mark>"
    document_channel.script(
        "cap table",
        found(filed["cap_table"], "content", "title", terms=("cap table",), highlight=snippet),
    )

    response = await api.get("/search", params={"q": "cap table"})

    assert response.status_code == 200
    [top] = response.json()
    assert top["type"] == "document"
    assert top["document"]["id"] == filed["cap_table"]["id"]
    assert top["highlight"] == snippet
    assert top["matched_fields"] == ["title", "content"]
    assert top["matched_terms"] == ["cap table"]


async def test_document_hits_carry_client_id_and_a_preview_not_the_content(
    api, document_channel, seeded, filed
):
    document_channel.script("fintech", found(filed["cap_table"], "content", terms=("fintech",)))

    [hit] = (await api.get("/search", params={"q": "fintech"})).json()

    assert set(hit) == {"type", "score", "matched_fields", "matched_terms", "highlight", "document"}
    assert hit["document"] == {
        "id": filed["cap_table"]["id"],
        "client_id": seeded["john"]["id"],
        "owner_name": "John Doe",
        "title": CAP_TABLE["title"],
        "content_preview": CAP_TABLE["content"][:300],
        "summary": filed["cap_table"]["summary"],
        "created_at": filed["cap_table"]["created_at"],
    }
    assert 0 < hit["score"] <= 1


@pytest.fixture
def rossi(client_channel, document_channel, seeded, filed) -> None:
    """`Rossi` matches Sofia's last name and email, and her certificate's content."""
    client_channel.script("Rossi", matched(seeded["sofia"], "substring", "last_name", "email"))
    document_channel.script("Rossi", found(filed["inheritance"], "content", terms=("Rossi",)))


async def test_a_name_lists_the_client_before_her_documents(api, seeded, filed, rossi):
    hits = (await api.get("/search", params={"q": "Rossi"})).json()

    assert [(hit["type"], hit.get("client", hit.get("document"))["id"]) for hit in hits] == [
        ("client", seeded["sofia"]["id"]),
        ("document", filed["inheritance"]["id"]),
    ]


MEMO = {"title": "NevisWealth onboarding memo", "content": "Welcome pack for new advisors."}
MEMO_PASSAGE = f"{MEMO['title']}\n{MEMO['content']}"  # the chunk the embedder sees (D-018)


@pytest.mark.parametrize("embedder", [FakeEmbedder({"NevisWealth": 2, MEMO_PASSAGE: 2})])
async def test_brief_example_neviswealth_lists_john_doe_above_a_document_both_channels_agree_on(
    api, client_channel, document_channel, seeded, embedder
):
    # The memo is the best document by keyword and by meaning (TASK-041, audit N1).
    memo = await add_document(api, seeded["john"], MEMO)
    client_channel.script("NevisWealth", matched(seeded["john"], "substring", "email"))
    document_channel.script("NevisWealth", found(memo, "title", terms=("NevisWealth",)))

    hits = (await api.get("/search", params={"q": "NevisWealth"})).json()

    assert [(hit["type"], hit.get("client", hit.get("document"))["id"]) for hit in hits] == [
        ("client", seeded["john"]["id"]),
        ("document", memo["id"]),
    ]


UTILITY_BILL = {
    "title": "Electricity bill March 2024",
    "content": "Con Edison electricity utility bill for 12 Main Street. Account holder: John Doe.",
}


async def test_brief_example_address_proof_finds_the_utility_bill_through_the_concept_map(
    api, document_channel, seeded, filed
):
    # The brief's example (PRD 002 story 8): the advisor names the purpose, not the document.
    bill = await add_document(api, seeded["john"], UTILITY_BILL)
    snippet = "Con Edison electricity <mark>utility</mark> <mark>bill</mark> for 12 Main Street."
    document_channel.script(
        "address proof",
        found(
            bill,
            "title",
            "content",
            terms=("utility bill", "electricity bill"),
            highlight=snippet,
        ),
    )

    hits = (await api.get("/search", params={"q": "address proof"})).json()

    # The service asked the document channel for the purpose's evidence (D-005).
    assert "utility bill" in [expansion.phrase for expansion in document_channel.expansions]
    assert [hit["document"]["id"] for hit in hits] == [bill["id"]]
    assert hits[0]["matched_terms"] == ["utility bill", "electricity bill"]
    assert "<mark>utility</mark> <mark>bill</mark>" in hits[0]["highlight"]


@pytest.mark.parametrize("kind", ["client", "document"])
async def test_type_filter_returns_only_that_type(api, rossi, kind):
    hits = (await api.get("/search", params={"q": "Rossi", "type": kind})).json()

    assert [hit["type"] for hit in hits] == [kind]


async def test_limit_caps_the_number_of_hits(api, rossi):
    hits = (await api.get("/search", params={"q": "Rossi", "limit": 1})).json()

    assert [hit["type"] for hit in hits] == ["client"]


@pytest.mark.parametrize(
    ("params", "field", "message"),
    [
        ({"type": "invoice"}, "type", "Input should be 'client' or 'document'"),
        ({"type": ""}, "type", "Input should be 'client' or 'document'"),
        ({"limit": 0}, "limit", "Input should be greater than or equal to 1"),
        ({"limit": 101}, "limit", "Input should be less than or equal to 100"),
        (
            {"limit": "ten"},
            "limit",
            "Input should be a valid integer, unable to parse string as an integer",
        ),
    ],
    ids=["unknown-type", "empty-type", "limit-zero", "limit-over-max", "limit-not-a-number"],
)
async def test_bad_type_or_limit_is_a_422_problem(api, params, field, message):
    response = await api.get("/search", params={"q": "Rossi", **params})

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {**INVALID_REQUEST, "errors": [{"field": field, "message": message}]}


async def test_limit_100_is_accepted(api, filed):
    response = await api.get("/search", params={"q": "Rossi", "limit": 100})

    assert response.status_code == 200


class UnavailableClientCandidates:
    async def owners(self, names):
        raise DatabaseUnavailable

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        raise DatabaseUnavailable


class UnavailableDocumentCandidates:
    def pdf_texts(self, ids):
        raise AssertionError("No PDF matches expected")

    async def nearest(self, vector, limit, *, owners=None, years=()):
        raise DatabaseUnavailable

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        raise DatabaseUnavailable


@pytest.mark.parametrize(
    "fakes",
    [
        {"client_candidates": UnavailableClientCandidates()},
        {"document_candidates": UnavailableDocumentCandidates()},
    ],
    ids=["client-channel", "document-channel"],
)
async def test_database_outage_is_a_503_problem(fakes):
    app = make_app(**fakes)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Service unavailable"


async def test_new_document_immediately_searchable_by_similar_passage():
    query = "employee shares vesting"
    text = "Grant\nRestricted stock units"
    app = make_app(embedder=FakeEmbedder({query: 2, text: 2}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        client = (await api.post("/clients", json=JOHN)).json()
        grant = await add_document(
            api, client, {"title": "Grant", "content": "Restricted stock units"}
        )
        await add_document(api, client, {"title": "Bill", "content": "Water"})

        [hit] = (await api.get("/search", params={"q": query})).json()
        keywords = await api.get("/search", params={"q": query, "mode": "keyword"})
        assert keywords.status_code == 200 and keywords.json() == []
        assert (await api.get("/search", params={"q": query, "mode": "other"})).status_code == 422

    assert hit["document"]["id"] == grant["id"]
    assert hit["matched_terms"] == []
    assert hit["highlight"] == "Grant Restricted stock units"


@pytest.mark.parametrize("embedder", [FakeEmbedder({"proof of income 2023": 1})])
async def test_similar_passages_cannot_drop_required_context_from_a_purpose(
    api, document_channel, embedder
):
    # Both tax returns are similar passages (the scripted embedder); only 2023 holds the year.
    client = (await api.post("/clients", json=JOHN)).json()
    returns = [
        await add_document(api, client, {"title": f"Tax return {year}", "content": "Filed."})
        for year in ["2023", "2024"]
    ]
    document_channel.script(
        "proof of income 2023", found(returns[0], "title", terms=("tax return",))
    )

    hits = (await api.get("/search", params={"q": "proof of income 2023"})).json()

    assert [hit["document"]["title"] for hit in hits] == ["Tax return 2023"]


@pytest.mark.parametrize("embedder", [FakeEmbedder({"vesting 2024": 1, "2023 and 2024": 1})])
async def test_year_narrows_similar_documents_even_without_a_known_purpose(api, embedder):
    client = (await api.post("/clients", json=JOHN)).json()
    for year in ["2023", "2024", "120240"]:
        await add_document(
            api, client, {"title": f"Grant {year}", "content": "Stock award details."}
        )

    result = await api.get("/search", params={"q": "vesting 2024"})
    assert [hit["document"]["title"] for hit in result.json()] == ["Grant 2024"]
    assert (await api.get("/search", params={"q": "2023 and 2024"})).json() == []


class OutageEmbedder(FakeEmbedder):
    """Embeds stored passages as usual; while `down`, query embedding fails like a broken model."""

    def __init__(self, dimensions: dict[str, int] | None = None, *, down: bool = False) -> None:
        super().__init__(dimensions)
        self.down = down

    async def query(self, text: str) -> Vector:
        if self.down:
            raise EmbeddingUnavailable from RuntimeError(text)
        return await super().query(text)


@pytest.mark.parametrize("embedder", [OutageEmbedder()])
async def test_brief_examples_keep_working_on_keywords_while_the_embedding_model_is_down(
    api, client_channel, document_channel, seeded, embedder
):
    bill = await add_document(api, seeded["john"], UTILITY_BILL)
    client_channel.script("NevisWealth", matched(seeded["john"], "substring", "email"))
    document_channel.script(
        "address proof", found(bill, "title", terms=("utility bill", "electricity bill"))
    )
    healthy = await api.get("/search", params={"q": "NevisWealth"})
    assert "X-Search-Degraded" not in healthy.headers

    embedder.down = True
    clients = await api.get("/search", params={"q": "NevisWealth"})
    documents = await api.get("/search", params={"q": "address proof"})
    only_documents = await api.get("/search", params={"q": "address proof", "type": "document"})

    for response in (clients, documents, only_documents):
        assert response.status_code == 200
        assert response.headers["X-Search-Degraded"] == "semantic"
    assert clients.json()[0]["client"] == seeded["john"]
    assert [hit["document"]["id"] for hit in documents.json()] == [bill["id"]]
    assert documents.json() == only_documents.json()
    # Client-only search never needs the model, so it is never degraded.
    john = await api.get("/search", params={"q": "NevisWealth", "type": "client"})
    assert "X-Search-Degraded" not in john.headers


LEDGERS = [{"title": f"Ledger {name}", "content": "Ledger entries."} for name in "AB"]


@pytest.mark.parametrize(
    "embedder", [OutageEmbedder({"ledger": 2, "Ledger A\nLedger entries.": 2})]
)
async def test_a_cursor_never_mixes_a_degraded_window_with_a_healthy_one(
    api, document_channel, seeded, embedder
):
    # A is the best keyword match and the only passage close in meaning, so both windows list
    # A then B, scored differently: 0.7 with the channels agreeing, 0.4 on keywords alone.
    a, b = [await add_document(api, seeded["john"], ledger) for ledger in LEDGERS]
    document_channel.script(
        "ledger",
        found(a, "title", terms=("ledger",)).model_copy(update={"rank": 0.2}),
        found(b, "title", terms=("ledger",)),
    )
    first = {"q": "ledger", "limit": 1}

    def resume(page: httpx.Response) -> dict:
        return first | {"cursor": page.headers["X-Next-Cursor"]}

    healthy = await api.get("/search", params=first)
    keyword = await api.get("/search", params=first | {"mode": "keyword"})
    assert keyword.headers["X-Next-Cursor"] != healthy.headers["X-Next-Cursor"]
    assert (await api.get("/search", params=resume(keyword))).status_code == 422
    embedder.down = True
    rest = await api.get("/search", params=resume(keyword) | {"mode": "keyword"})
    assert [h["document"]["id"] for h in rest.json()] == [b["id"]]
    assert "X-Search-Degraded" not in rest.headers
    degraded = await api.get("/search", params=first)
    assert degraded.status_code == 200
    assert (await api.get("/search", params=resume(keyword))).status_code == 422
    assert [h["document"]["id"] for h in healthy.json() + degraded.json()] == [a["id"], a["id"]]
    assert healthy.json()[0]["score"] > degraded.json()[0]["score"]

    rest = await api.get("/search", params=resume(degraded))
    assert [h["document"]["id"] for h in rest.json()] == [b["id"]]
    assert rest.headers["X-Search-Degraded"] == "semantic"
    assert (await api.get("/search", params=resume(healthy))).status_code == 422
    embedder.down = False
    assert (await api.get("/search", params=resume(degraded))).status_code == 422
    assert (await api.get("/search", params=resume(healthy))).status_code == 200


class FailingNearest:
    """No keyword matches; the semantic query fails with `error`."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def pdf_texts(self, ids):
        raise AssertionError("No PDF matches expected")

    async def nearest(self, vector, limit, *, owners=None, years=()):
        raise self.error

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        return []


@pytest.mark.parametrize(
    ("fakes", "status"),
    [
        (
            {
                "document_candidates": UnavailableDocumentCandidates(),
                "embedder": OutageEmbedder(down=True),
            },
            503,
        ),
        ({"document_candidates": FailingNearest(DatabaseUnavailable())}, 503),
        ({"document_candidates": FailingNearest(RuntimeError("bad SQL"))}, 500),
    ],
    ids=["model-and-database-down", "semantic-query-connection-lost", "semantic-query-bug"],
)
async def test_only_a_model_failure_degrades_search_database_errors_keep_their_status(
    fakes, status
):
    app = make_app(**fakes)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as api:
        response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == status  # D-058
    assert response.headers["content-type"] == "application/problem+json"
    assert "X-Search-Degraded" not in response.headers


async def test_client_id_search_returns_only_the_selected_namesakes_documents(api, seeded):
    other = (await api.post("/clients", json={**JOHN, "email": "other@example.org"})).json()
    for owner in (seeded["john"], other):
        await add_document(api, owner, {"title": "John", "content": "Utility bill"})

    hits = (await api.get("/search", params={"q": "John", "client_id": other["id"]})).json()
    assert [h["type"] for h in hits] == ["document"]
    assert hits[0]["document"]["client_id"] == other["id"]


async def test_scoped_cursor_cannot_be_replayed_globally_even_with_identical_hits(api, seeded):
    john = seeded["john"]
    for title in ("April", "May"):
        await add_document(api, john, {"title": title, "content": "Utility bill"})
    params = {"q": "address proof", "limit": 1, "type": "document", "mode": "keyword"}
    page = await api.get("/search", params={**params, "client_id": john["id"]})
    params["cursor"] = page.headers["X-Next-Cursor"]
    second = await api.get("/search", params={**params, "client_id": john["id"]})
    assert second.json()[0]["document"]["id"] != page.json()[0]["document"]["id"]
    assert (await api.get("/search", params=params)).status_code == 422


@pytest.mark.parametrize("value", ["not-a-uuid", "00000000-0000-0000-0000-000000000001"])
async def test_client_id_is_a_uuid_and_incompatible_with_client_hits(api, value):
    response = await api.get("/search", params={"q": "Jane", "type": "client", "client_id": value})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "client_id"


@pytest.mark.parametrize("embedder", [FakeEmbedder({"vesting": 1})])
async def test_client_id_limits_semantic_matches_without_global_fallback(api, seeded, embedder):
    for name in ("john", "jane"):
        await add_document(api, seeded[name], CAP_TABLE)
    params = {"q": "vesting", "client_id": seeded["jane"]["id"]}
    hits = (await api.get("/search", params=params)).json()
    assert [h["document"]["client_id"] for h in hits] == [params["client_id"]]
    assert hits[0]["matched_terms"] == []
    for key in (seeded["sofia"]["id"], str(UUID(int=1))):
        assert (await api.get("/search", params={**params, "client_id": key})).json() == []
