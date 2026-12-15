"""Read-only checks on the explicitly configured reviewer deployment."""

from pathlib import Path

import httpx
import pytest
from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tests.live import checks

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
        pass  # Avoid printing the validation exception chain.
    pytest.fail("Check SEARCH_API_LIVE_URL and SEARCH_API_LIVE_KEY", pytrace=False)


@pytest.fixture(scope="module")
def api(live):
    with httpx.Client(base_url=live.url, timeout=60, follow_redirects=False) as client:
        yield client


def test_semantic_search_and_stored_summary(api, live, capsys):
    first, repeat = checks.semantic(api, live.key)
    with capsys.disabled():
        print(f"Semantic search first={first:.3f}s repeat={repeat:.3f}s")


def test_health_checks_the_database_without_auth(api):
    checks.health(api)


def test_swagger_authorize_matches_search(api):
    checks.swagger(api)


def test_missing_key_challenge(api):
    checks.challenge(api, invalid=False)


def test_invalid_key_challenge(api):
    checks.challenge(api, invalid=True)


def test_client_ranking(api, live):
    checks.client(api, live.key)


def test_address_ranking(api, live):
    checks.address(api, live.key)


def test_unrelated_search_is_empty(api, live):
    checks.unrelated(api, live.key)


def test_public_walkthroughs_match_the_release(api):
    gallery = Path("docs/demos")
    index = api.get("/walkthroughs/index.html")
    assert index.status_code == 200
    # Vercel can append a toolbar script to the complete preview page.
    assert index.content.startswith((gallery / "index.html").read_bytes())
    for clip in sorted(gallery.glob("*.mp4")):
        response = api.get(f"/walkthroughs/{clip.name}", headers={"Range": "bytes=0-31"})
        assert response.status_code == 206, clip.name
        assert response.headers["content-type"].startswith("video/mp4"), clip.name
        assert response.headers["content-range"] == f"bytes 0-31/{clip.stat().st_size}", clip.name
        with clip.open("rb") as stream:
            assert response.content == stream.read(32), clip.name
