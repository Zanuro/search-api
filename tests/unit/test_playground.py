"""The public page contains no data or credentials and uses same-origin assets."""

import httpx
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.factory import build_app


@pytest.mark.parametrize("protected", [False, True])
async def test_playground_public_but_never_embeds_a_key(protected):
    key = "private-example-key"
    app = build_app(Settings(use_fakes=True, api_keys=(SecretStr(key),) if protected else ()))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        page = await api.get("/")
        assert page.status_code == 200
        assert "Search playground" in page.text
        assert 'data-auth="' + str(protected).lower() + '"' in page.text
        assert "connect-src 'self'" in page.headers["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
        assert key not in page.text
        assert "/" not in (await api.get("/openapi.json")).json()["paths"]
        for asset in ["app.js", "style.css"]:
            url = "/playground/" + asset
            assert url in page.text
            res = await api.get(url)
            assert res.status_code == 200
            assert key not in res.text
        if protected:
            assert (await api.get("/search?q=Demo")).status_code == 401


async def test_playground_matches_the_api_name(api):
    response = await api.get("/")
    assert "<title>Nevis Search API" in response.text
    assert "</svg>Nevis</strong>" in response.text
