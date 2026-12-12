"""Only two fictional documents cross the Groq boundary in this lane."""

import httpx
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.factory import build_app
from search_api.seed import DEFAULT_DATASET, load_dataset


@pytest.fixture
def golden():
    return load_dataset(DEFAULT_DATASET)


@pytest.fixture
def migrations():
    return discover_migrations(MIGRATIONS_DIR)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("key", "facts"), [("jd_utility", ("84.20", "main")), ("eb_rsu", ("2000", "quarter"))]
)
async def test_keyed_upload_summarizes_golden_facts(empty_database, migrations, golden, key, facts):
    settings = Settings(database_url=SecretStr(empty_database), use_fakes=False)
    if not settings.groq_api_key:
        pytest.skip("SEARCH_API_GROQ_API_KEY is unset")
    await migrate(empty_database, migrations)
    app = build_app(settings)
    document = next(doc for doc in golden.documents if doc.key == key)
    client = next(c for c in golden.clients if c.key == document.client)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api,
    ):
        owner = (await api.post("/clients", json=client.model_dump(mode="json"))).json()["id"]
        response = await api.post(f"/clients/{owner}/documents", json=document.model_dump())

    assert response.status_code == 201
    body = response.json()
    assert body["summary_source"] == "llm"
    tags = body["tags"]
    assert 1 <= len(tags) <= 8
    assert all(1 <= len(tag) <= 40 and tag == tag.lower() for tag in tags)
    if key == "jd_utility":
        assert "proof of address" in tags
    summary = body["summary"].lower().replace(",", "")
    for fact in facts:
        assert fact in summary
