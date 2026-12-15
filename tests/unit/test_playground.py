"""The public page contains no data or credentials and uses same-origin assets."""

from pathlib import Path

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
    assert 'src="/playground/nevis.svg" alt="Nevis"' in response.text
    assert "Assignment demo" in response.text
    for route in ["/", "/docs"]:
        assert 'rel="icon" href="/playground/favicon.svg"' in (await api.get(route)).text
    for asset in ["nevis.svg", "favicon.svg"]:
        svg = await api.get("/playground/" + asset)
        assert svg.headers["content-type"] == "image/svg+xml"
        assert "<path" in svg.text and "<script" not in svg.text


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
    for asset in ["app.js", "sample.js", "meeting.js"]:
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


@pytest.mark.parametrize(
    ("name", "reference", "status"),
    [
        ("bank-statement.pdf", "CEDAR2841", 201),
        ("payslip.pdf", "LARK6732", 201),
        ("harbour-statements.pdf", "HARBOUR2021", 202),
    ],
)
async def test_public_demo_pdfs_are_readable_by_the_real_importer(api, name, reference, status):
    public = await api.get("/playground/samples/" + name)
    assert public.status_code == 200
    assert public.headers["content-type"] == "application/pdf"
    if name == "harbour-statements.pdf":
        assert public.content == (Path("docs/samples") / name).read_bytes()
    owner = await api.post(
        "/clients", json={"first_name": "Nora", "last_name": "Reed", "email": "nr@example.org"}
    )
    path = f"/clients/{owner.json()['id']}/documents/upload"
    response = await api.post(path, files={"file": (name, public.content, "application/pdf")})
    assert response.status_code == status
    doc = await api.get("/documents/" + response.json()["id"])
    body = doc.json()["content"]
    assert "Nora Reed" in body and "FICTIONAL SAMPLE" in body
    assert reference in body
