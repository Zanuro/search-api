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


async def test_sample_generator_is_a_module_served_with_the_page(api):
    """The generator lives in its own same-origin ES module (TASK-051), so the browser checks can
    import it with a fixed seed; the page loads the app as a module that imports it."""
    page = (await api.get("/")).text
    assert '<script type="module" src="/playground/app.js"></script>' in page
    module = await api.get("/playground/sample.js")
    assert module.status_code == 200
    assert "javascript" in module.headers["content-type"]
    assert "export function createSample(" in module.text
    assert 'from "./sample.js"' in (await api.get("/playground/app.js")).text


async def test_playground_scripts_insert_data_as_text_and_use_no_example_org(api):
    """Data reaches the DOM only through text APIs (CSP and D-068: links are never rendered as
    markup), and generated emails use fictional firm or personal domains, not example.org."""
    for asset in ["app.js", "sample.js"]:
        source = (await api.get("/playground/" + asset)).text
        assert source, asset
        for sink in ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("]:
            assert sink not in source, (asset, sink)
        assert "example.org" not in source, asset


async def test_profile_uses_the_reviewed_evidence_phrases(api):
    import json
    from html import unescape

    from search_api.search.concept_map import CONCEPTS

    page = (await api.get("/")).text
    assert 'data-evidence="' in page
    mapping = json.loads(unescape(page.split('data-evidence="')[1].split('"')[0]))
    assert set(mapping) == {
        "proof of address",
        "proof of identity",
        "proof of income",
        "source of wealth",
        "proof of employment",
    }
    assert mapping == {c.name: list(c.evidence) for c in CONCEPTS if c.name in mapping}


async def test_upload_surfaces_warn_about_optional_hosted_processing():
    app = build_app(Settings(use_fakes=True))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        script = await api.get("/playground/app.js")
        route = (await api.get("/openapi.json")).json()["paths"]["/clients/{client_id}/documents"]
        assert "Groq" in script.text
        assert "Groq" in route["post"]["description"]
