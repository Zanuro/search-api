"""GET /search end to end over Postgres with the golden dataset (as after `make seed`).

The brief's client example is a hard assertion here (PRD 002 story 21), and so is every golden
client query (`evals/datasets/search_golden.json`, PRD 002 stories 2-6) and the keyword document
queries (stories 7, 10, 11, 13, 14).
"""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from psycopg import AsyncConnection
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.embeddings.fake import FakeEmbedder
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET, load_dataset, seed

GOLDEN = json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))
EMAIL_BY_KEY = {client["key"]: client["email"] for client in GOLDEN["clients"]}
TITLE_BY_KEY = {document["key"]: document["title"] for document in GOLDEN["documents"]}
# Purpose queries the concept map answers (D-005); the paraphrase ones wait for TASK-011.
CONCEPT_QUERIES = ["doc-proof-of-residence", "doc-identity", "doc-income", "doc-source-of-wealth"]
CLIENT_QUERIES = [
    "client-typo",
    "client-accent-insensitive",
    "client-full-name",
    "client-email-fragment",
    "client-description",
    "client-last-name-shared",
]


@pytest.fixture
async def api(empty_database: str) -> AsyncIterator[httpx.AsyncClient]:
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    app = build_app(Settings(database_url=SecretStr(empty_database), use_fakes=False))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api,
    ):
        report = await seed(api, load_dataset(DEFAULT_DATASET))
        assert report.created_clients == 8
        yield api


async def test_brief_example_neviswealth_finds_john_doe_first_by_email(api):
    response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == 200
    top = response.json()[0]
    assert top["type"] == "client"
    assert top["client"]["email"] == "john.doe@neviswealth.com"
    assert "email" in top["matched_fields"]
    # Noah Wealthy is a near miss: pg_trgm similarity('neviswealth', 'noah wealthy') = 0.25 < 0.3.
    clients = [hit["client"]["email"] for hit in response.json() if hit["type"] == "client"]
    assert clients == ["john.doe@neviswealth.com"]


@pytest.mark.parametrize("query", ["John Doe", "Doe John", "JOHN.DOE@NEVISWEALTH.COM"])
async def test_exact_lookup_excludes_clients_similar_only_by_name_or_domain(api, query):
    other = await api.post(
        "/clients",
        json={"first_name": "Janet", "last_name": "Cole", "email": "janet@neviswealth.com"},
    )
    assert other.status_code == 201

    hits = (await api.get("/search", params={"q": query})).json()

    assert [h["client"]["email"] for h in hits if h["type"] == "client"] == [
        "john.doe@neviswealth.com"
    ]
    if query == "John Doe":
        assert any(h["type"] == "document" for h in hits)


async def test_neviswealth_lists_john_doe_above_a_document_both_channels_agree_on(
    api, empty_database
):
    # Not in the golden seed: a memo that is the best document by keyword (its title) and by
    # meaning, so it fuses to the top document score (TASK-041, audit N1).
    [john] = (await api.get("/search", params={"q": "NevisWealth", "type": "client"})).json()
    memo = await api.post(
        f"/clients/{john['client']['id']}/documents",
        json={"title": "NevisWealth onboarding memo", "content": "Welcome pack for new advisors."},
    )
    # This lane's FakeEmbedder keeps passages orthogonal to queries; storing the query's own
    # vector as the memo's passage makes the semantic channel rank it first.
    query_vector = await FakeEmbedder().query("NevisWealth")
    async with await AsyncConnection.connect(empty_database, autocommit=True) as conn:
        await conn.execute(
            "UPDATE document_chunks SET embedding = %s::vector WHERE document_id = %s",
            (str(query_vector), memo.json()["id"]),
        )

    hits = (await api.get("/search", params={"q": "NevisWealth"})).json()

    assert [(hit["type"], hit.get("client", hit.get("document"))["id"]) for hit in hits[:2]] == [
        ("client", john["client"]["id"]),
        ("document", memo.json()["id"]),
    ]
    assert "title" in hits[1]["matched_fields"]  # the keyword channel's evidence


async def test_cap_table_finds_the_cap_table_document_first_with_a_highlight(api):
    response = await api.get("/search", params={"q": "cap table"})

    assert response.status_code == 200
    top = response.json()[0]
    assert top["type"] == "document"
    assert top["document"]["title"] == "Angel investment cap table"
    assert "<mark>cap</mark> <mark>table</mark>" in top["highlight"]
    assert "content" not in top["document"]
    assert len(top["document"]["content_preview"]) <= 300


async def test_rossi_lists_the_client_before_her_documents(api):
    hits = (await api.get("/search", params={"q": "Rossi"})).json()

    assert hits[0]["type"] == "client"
    assert hits[0]["client"]["email"] == EMAIL_BY_KEY["sofia_rossi"]
    documents = [hit for hit in hits if hit["type"] == "document"]
    assert {hit["document"]["title"] for hit in documents} == {"Certificate of inheritance"}
    assert {hit["document"]["client_id"] for hit in documents} == {hits[0]["client"]["id"]}


@pytest.mark.parametrize("kind", ["client", "document"])
async def test_type_and_limit_narrow_the_results(api, kind):
    hits = (await api.get("/search", params={"q": "Rossi", "type": kind, "limit": 1})).json()

    assert [hit["type"] for hit in hits] == [kind]


async def test_a_new_document_is_searchable_in_the_very_next_request(api):
    [sofia] = (await api.get("/search", params={"q": "Rossi", "type": "client"})).json()
    created = await api.post(
        f"/clients/{sofia['client']['id']}/documents",
        json={"title": "Vineyard valuation", "content": "Appraisal of the Chianti estate."},
    )

    hits = (await api.get("/search", params={"q": "chianti appraisal"})).json()

    assert [hit["document"]["id"] for hit in hits] == [created.json()["id"]]


@pytest.mark.parametrize(
    "query",
    [
        "%",
        "_",
        "%%",
        "\\",
        "'",
        '"',
        "@",
        ".",
        "*",
        "' OR '1'='1",
        "'; DROP TABLE clients; --",
        "doe\x00",
        "\x00%",
        "😀",
        "a%b_c",
        "a:b & !c | d",
    ],
)
async def test_odd_input_never_fails_and_never_matches_everything(api, query):
    response = await api.get("/search", params={"q": query})

    assert response.status_code == 200
    assert len([hit for hit in response.json() if hit["type"] == "client"]) < 8
    assert len([hit for hit in response.json() if hit["type"] == "document"]) < 18


# Moved from the unit lane, where the in-memory Fake used to match (TASK-040, D-063).
async def test_query_is_trimmed_and_case_insensitive(api):
    hits = (await api.get("/search", params={"q": "  VINEYARD \t", "type": "client"})).json()

    assert [hit["client"]["email"] for hit in hits] == [EMAIL_BY_KEY["sofia_rossi"]]
    assert hits[0]["matched_fields"] == ["description"]
    assert hits[0]["matched_terms"] == ["VINEYARD"]


async def test_name_matches_rank_above_description_matches(api):
    neighbour = {
        "first_name": "Ann",
        "last_name": "Lee",
        "email": "ann@example.com",
        "description": "Neighbour of the Doe family.",
    }
    assert (await api.post("/clients", json=neighbour)).status_code == 201

    hits = (await api.get("/search", params={"q": "doe", "type": "client"})).json()

    assert hits[-1]["client"]["email"] == "ann@example.com"
    assert hits[-1]["matched_fields"] == ["description"]
    assert {hit["client"]["last_name"] for hit in hits[:-1]} == {"Doe"}
    assert hits[0]["score"] > hits[-1]["score"]


async def test_an_unrelated_query_returns_an_empty_list(api):
    response = await api.get("/search", params={"q": "quantum chromodynamics"})

    assert response.status_code == 200
    assert response.json() == []


async def test_words_beside_a_purpose_narrow_the_expansion(api):
    # D-035: `John address proof` keeps John's bill; Sofia Rossi has no proof of address.
    johns = (await api.get("/search", params={"q": "John address proof"})).json()
    rossis = (await api.get("/search", params={"q": "Rossi address proof"})).json()

    assert TITLE_BY_KEY["jd_utility"] in [hit["document"]["title"] for hit in johns[:3]]
    assert [hit for hit in rossis if hit["type"] == "document"] == []


@pytest.mark.parametrize("query_id", CLIENT_QUERIES)
async def test_golden_client_query(api, query_id):
    golden = next(query for query in GOLDEN["queries"] if query["id"] == query_id)

    response = await api.get("/search", params={"q": golden["q"]})

    assert response.status_code == 200
    emails = [hit["client"]["email"] for hit in response.json() if hit["type"] == "client"]
    if "expect_top" in golden:
        assert emails[:1] == [EMAIL_BY_KEY[key] for key in golden["expect_top"]]
    if "expect_any_top3" in golden:
        expected = {EMAIL_BY_KEY[key] for key in golden["expect_any_top3"]}
        assert expected & set(emails[:3]), f"none of {expected} in top 3: {emails[:3]}"


async def test_brief_example_address_proof_finds_the_utility_bill_in_the_top_3(api):
    response = await api.get("/search", params={"q": "address proof"})

    assert response.status_code == 200
    top3 = response.json()[:3]
    [bill] = [
        hit
        for hit in top3
        if hit["type"] == "document" and hit["document"]["title"] == TITLE_BY_KEY["jd_utility"]
    ]
    document = (await api.get(f"/documents/{bill['document']['id']}")).json()
    assert document["summary_source"] == "extractive"
    assert document["tags"] == []
    assert bill["matched_fields"] == ["title", "content"]
    assert bill["matched_terms"] == ["utility bill", "electricity bill"]
    assert "<mark>utility</mark> <mark>bill</mark>" in bill["highlight"].lower()


@pytest.mark.parametrize("query_id", CONCEPT_QUERIES)
async def test_golden_concept_query(api, query_id):
    golden = next(query for query in GOLDEN["queries"] if query["id"] == query_id)

    response = await api.get("/search", params={"q": golden["q"]})

    assert response.status_code == 200
    titles = [hit.get("document", {}).get("title") for hit in response.json()]
    depth, keys = next(
        (depth, golden[field])
        for depth, field in ((3, "expect_any_top3"), (5, "expect_any_top5"))
        if field in golden
    )
    expected = {TITLE_BY_KEY[key] for key in keys}
    assert expected & set(titles[:depth]), f"none of {expected} in top {depth}: {titles[:depth]}"


async def test_a_precise_evidence_query_is_not_widened_to_its_purpose(api):
    # Directional (D-005): `utility bill` finds the bill, not every proof of address.
    hits = (await api.get("/search", params={"q": "utility bill"})).json()

    assert [hit["document"]["title"] for hit in hits] == [TITLE_BY_KEY["jd_utility"]]
    assert hits[0]["matched_terms"] == ["utility bill"]


async def test_page_boundaries_in_postgres(api):
    john = (await api.get("/search", params={"q": "NevisWealth", "type": "client"})).json()[0][
        "client"
    ]
    path = f"/clients/{john['id']}/documents"
    docs = (await api.get(path)).json()
    assert len(docs) > 1
    head = await api.get(path, params={"limit": 1})
    tail = await api.get(path, params={"cursor": head.headers["X-Next-Cursor"]})
    assert head.json() + tail.json() == docs
    assert "X-Next-Cursor" not in tail.headers
    for filters in ({"type": "client", "q": "a"}, {"q": "Rossi"}):
        expected = (await api.get("/search", params=filters)).json()
        assert len(expected) > 1
        head = await api.get("/search", params=filters | {"limit": 1})
        tail = await api.get("/search", params=filters | {"cursor": head.headers["X-Next-Cursor"]})
        assert head.json() + tail.json() == expected


async def test_named_owner_filters_both_channels_before_paging(api, empty_database):
    twin = (
        await api.post(
            "/clients",
            json={"first_name": "Maria", "last_name": "Garcia", "email": "second@example.org"},
        )
    ).json()
    path = f"/clients/{twin['id']}/documents"
    await api.post(path, json={"title": "Second bill", "content": "Electricity bill for a home."})
    vector = await FakeEmbedder().query("proof of address")
    async with await AsyncConnection.connect(empty_database, autocommit=True) as conn:
        await conn.execute("UPDATE document_chunks SET embedding = %s::vector", (str(vector),))
    params = {"q": "Maria Garcia proof of address", "type": "document", "limit": 1}
    titles = []
    for _ in range(5):
        response = await api.get("/search", params=params)
        assert response.status_code == 200
        titles.extend(h["document"]["title"] for h in response.json())
        if not (cursor := response.headers.get("X-Next-Cursor")):
            break
        params["cursor"] = cursor
    assert set(titles) >= {"Second bill", TITLE_BY_KEY["mg_bank"], TITLE_BY_KEY["mg_water"]}
    assert set(titles) <= {
        "Second bill",
        TITLE_BY_KEY["mg_bank"],
        TITLE_BY_KEY["mg_water"],
        TITLE_BY_KEY["mg_tax"],
    }
    assert len(titles) == len(set(titles))


@pytest.mark.parametrize(
    ("q", "keys"),
    [
        ("Jane pension", {"jn_pension"}),
        ("Emma Brown tax", {"eb_rsu", "eb_payslip"}),
        ("proof of address for María García", {"mg_water", "mg_bank"}),
        ("Maria Garcia passport", set()),
    ],
)
async def test_exact_owner_narrows_documents(api, q, keys):
    response = await api.get("/search", params={"q": q})
    assert {h["document"]["title"] for h in response.json() if h["type"] == "document"} == {
        TITLE_BY_KEY[k] for k in keys
    }


async def test_property_evidence_excludes_unrelated_sales(api):
    client = (await api.get("/search", params={"q": "Jane", "type": "client"})).json()[0]["client"]
    path = f"/clients/{client['id']}/documents"
    await api.post(
        path, json={"title": "Share sale agreement", "content": "Sale of company shares."}
    )
    response = await api.get("/search", params={"q": "property documents", "type": "document"})
    titles = {h["document"]["title"] for h in response.json()}
    assert titles == {TITLE_BY_KEY["lo_lease"], TITLE_BY_KEY["sr_sale"]}


@pytest.mark.parametrize("mode", ["hybrid", "keyword"])
async def test_owner_tax_filing_by_year_does_not_substitute_the_nearest_year(api, mode):
    params = {"q": "Maria Garcia 2023 tax filing", "type": "document", "mode": mode}
    response = await api.get("/search", params=params)
    assert response.status_code == 200
    assert [h["document"]["title"] for h in response.json()] == ["2023 tax return"]

    params["q"] = "Maria Garcia 2021 tax filing"
    absent = await api.get("/search", params=params)
    assert absent.status_code == 200 and absent.json() == []


async def test_client_id_scopes_both_modes_to_one_owner_even_with_shared_names(api):
    for email in ("alex@example.org", "another@example.org"):
        owner = (
            await api.post(
                "/clients", json={"first_name": "Alex", "last_name": "Reed", "email": email}
            )
        ).json()
        path = f"/clients/{owner['id']}/documents"
        doc = await api.post(path, json={"title": "April", "content": "Utility bill, 2025."})
        assert doc.status_code == 201
    for mode in ("hybrid", "keyword"):
        params = {"client_id": owner["id"], "q": "2025 proof of address", "mode": mode}
        hits = (await api.get("/search", params=params)).json()
        assert [h["document"]["id"] for h in hits] == [doc.json()["id"]]


@pytest.mark.parametrize(
    ("name", "ref", "page", "status"),
    [
        ("bank-statement.pdf", "CEDAR2841", 1, 201),
        ("harbour-statements.pdf", "HARBOUR2021", 21, 202),
    ],
)
async def test_pdf_citation_points_to_the_original_page(api, name, ref, page, status):
    owner = (await api.get("/search?q=Jane&type=client")).json()[0]["client"]["id"]
    raw = await asyncio.to_thread(Path("src/search_api/web/assets/samples", name).read_bytes)
    saved = await api.post(f"/clients/{owner}/documents/upload", files={"file": (name, raw)})
    assert saved.status_code == status
    if status == 202:
        assert (await api.get(saved.headers["location"])).json()["status"] == "ready"
    doc = (await api.get("/documents/" + saved.json()["id"])).json()
    for mode in ("keyword", "hybrid"):
        params = {"q": ref.lower(), "mode": mode, "client_id": owner}
        hit = (await api.get("/search", params=params)).json()[0]
        source = hit["source"]
        assert source["page"] == page
        assert ref in source["excerpt"] == doc["content"][source["start"] : source["end"]]
        assert "HARBOUR2020" not in source["excerpt"]
    if page == 21:
        params["q"] = "bill HARBOUR2021"
        hit = (await api.get("/search", params=params)).json()[0]
        assert hit["source"]["page"] == 21
