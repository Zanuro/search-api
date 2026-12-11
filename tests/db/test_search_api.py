"""GET /search end to end over Postgres with the golden dataset (as after `make seed`).

The brief's client example is a hard assertion here (PRD 002 story 21), and so is every golden
client query (`evals/datasets/search_golden.json`, PRD 002 stories 2-6).
"""

import json
from collections.abc import AsyncIterator

import httpx
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET, load_dataset, seed

GOLDEN = json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))
EMAIL_BY_KEY = {client["key"]: client["email"] for client in GOLDEN["clients"]}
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


@pytest.mark.parametrize(
    "query",
    ["%", "_", "\\", "'", "' OR '1'='1", "'; DROP TABLE clients; --", "doe\x00", "😀", "a%b_c"],
)
async def test_odd_input_never_fails_and_never_matches_everything(api, query):
    response = await api.get("/search", params={"q": query})

    assert response.status_code == 200
    assert len(response.json()) < 8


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
