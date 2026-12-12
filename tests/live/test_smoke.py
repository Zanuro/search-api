"""Read-only checks on the explicitly configured reviewer deployment."""

import httpx
import pytest
from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

pytestmark = pytest.mark.live


class LiveSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_LIVE_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    url: str = Field(pattern=r"^https://[a-z0-9-]+\.vercel\.app$")
    key: SecretStr = Field(min_length=1)

    @field_validator("key")
    @classmethod
    def _single_key(cls, key: SecretStr) -> SecretStr:
        token = key.get_secret_value()
        if not token.isascii() or not token.isprintable() or " " in token or "," in token:
            raise ValueError("Expected a single key")
        return key


@pytest.fixture(scope="module")
def live():
    try:
        return LiveSettings()
    except ValidationError:
        pytest.fail("Check SEARCH_API_LIVE_URL and SEARCH_API_LIVE_KEY", pytrace=False)


@pytest.fixture(scope="module")
def api(live):
    with httpx.Client(base_url=live.url, timeout=60, follow_redirects=False) as client:
        yield client


def test_health_checks_the_database_without_auth(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_search_challenges_anonymous_reviewers(api):
    response = api.get("/search", params={"q": "NevisWealth"})
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["www-authenticate"] == "ApiKey"
    assert response.json()["status"] == 401


def test_swagger_authorize_matches_search(api):
    ui = api.get("/docs")
    assert ui.status_code == 200
    assert "SwaggerUIBundle" in ui.text and "/openapi.json" in ui.text
    schema = api.get("/openapi.json").json()
    assert schema["components"]["securitySchemes"]["ApiKey"] == {
        "type": "apiKey",
        "name": "X-API-Key",
        "in": "header",
    }
    assert schema["paths"]["/search"]["get"]["security"] == [{"ApiKey": []}]


def _search(api, live, query):
    response = api.get(
        "/search", params={"q": query}, headers={"X-API-Key": live.key.get_secret_value()}
    )
    assert response.status_code == 200
    return response.json()


def test_neviswealth_ranks_john_doe_first(api, live):
    first = _search(api, live, "NevisWealth")[0]
    assert first["type"] == "client"
    assert first["client"]["email"] == "john.doe@neviswealth.com"


def test_address_proof_ranks_utility_bill_in_top_three(api, live):
    hits = _search(api, live, "address proof")
    assert any(
        hit["type"] == "document"
        and hit["document"]["title"] == "Electricity bill March 2024"
        and "utility bill" in hit["document"]["content_preview"].lower()
        for hit in hits[:3]
    )
