"""Reviewer credentials gate every data operation, including invalid requests."""

import hmac
from unittest.mock import patch

import httpx
import pytest
from openapi_spec_validator import validate
from pydantic import SecretStr
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from search_api.factory import create_app_from_env
from search_api.web.auth import API_KEY_FINGERPRINT, RequestGuard


@pytest.fixture
async def protected(monkeypatch):
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    monkeypatch.setenv("SEARCH_API_API_KEYS", "first-example, second-example")
    transport = httpx.ASGITransport(app=create_app_from_env())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        yield api


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("DELETE", "/clients/unknown"),
        ("DELETE", "/documents/unknown"),
        ("POST", "/clients"),
        ("GET", "/clients/unknown"),
        ("POST", "/clients/unknown/documents"),
        ("GET", "/clients/unknown/documents"),
        ("GET", "/documents/unknown"),
        ("GET", "/search?q=john"),
    ],
)
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong-example"}])
async def test_data_routes_challenge_missing_and_incorrect_keys(protected, method, path, headers):
    response = await protected.request(method, path, headers=headers)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "ApiKey"
    assert response.headers["Content-Type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Unauthorized",
        "status": 401,
        "detail": "Missing or invalid X-API-Key.",
    }


@pytest.mark.parametrize("key", ["first-example", "second-example"])
async def test_each_configured_key_grants_read_write_and_search(protected, key):
    protected.headers["X-API-Key"] = key
    client = await protected.post(
        "/clients", json={"first_name": "Ada", "last_name": "Lee", "email": "ada@example.com"}
    )
    assert client.status_code == 201
    owner = client.headers["location"]
    assert (await protected.get(owner)).json() == client.json()
    documents = f"{owner}/documents"
    bill = await protected.post(documents, json={"title": "Bill", "content": "Gas bill"})
    assert bill.status_code == 201
    assert (await protected.get(bill.headers["location"])).json() == bill.json()
    assert (await protected.get(documents)).json() == [bill.json()]
    hits = await protected.get("/search?q=ada")
    assert hits.status_code == 200
    assert hits.json()[0]["client"]["email"] == "ada@example.com"
    assert (await protected.delete(bill.headers["location"])).status_code == 204
    assert (await protected.delete(owner)).status_code == 204


@pytest.mark.parametrize("path", ["/clients", "/clients/unknown/documents"])
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong-example"}])
async def test_bad_json_does_not_preempt_authentication(protected, path, headers):
    response = await protected.post(
        path, content="{", headers={"Content-Type": "application/json", **headers}
    )
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "ApiKey"
    assert response.json()["status"] == 401


async def test_authorized_bad_json_gets_the_normal_validation_problem(protected):
    response = await protected.post(
        "/clients",
        content="{",
        headers={"Content-Type": "application/json", "X-API-Key": "first-example"},
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "body"


async def test_openapi_documents_the_challenge_only_on_protected_operations(protected):
    spec = (await protected.get("/openapi.json")).json()
    validate(spec)
    assert spec["components"]["securitySchemes"]["ApiKey"] == {
        "type": "apiKey",
        "in": "header",
        "name": "X-API-Key",
    }
    for path, methods in spec["paths"].items():
        for operation in methods.values():
            if path == "/health":
                assert "security" not in operation
                assert "401" not in operation["responses"]
                continue
            assert operation["security"] == [{"ApiKey": []}]
            challenge = operation["responses"]["401"]
            assert challenge["headers"]["WWW-Authenticate"]["schema"]["example"] == "ApiKey"
            assert challenge["content"]["application/problem+json"]["example"]["status"] == 401
            limited = operation["responses"]["429"]  # The per-key budget (D-069).
            assert limited["headers"]["Retry-After"]["schema"]["type"] == "integer"
            assert limited["content"]["application/problem+json"]["example"]["status"] == 429


async def test_auth_failures_are_logged_without_credentials_or_client_data(protected, caplog):
    with caplog.at_level("DEBUG", logger="search_api"):
        for key in ["wrong-example", "first-example"]:
            response = await protected.post(
                "/clients", json={"email": "private@example.com"}, headers={"X-API-Key": key}
            )
            assert key not in response.text
    assert "API key rejected" in caplog.text
    for secret in ["wrong-example", "first-example", "second-example", "private@example.com"]:
        assert secret not in caplog.text


@pytest.mark.parametrize("value", ["one,,two", "bad token", ",", "bad\ntoken", "é"])
def test_malformed_key_list_fails_startup_without_exposing_values(monkeypatch, value):
    monkeypatch.setenv("SEARCH_API_API_KEYS", value)
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    with pytest.raises(SystemExit) as exc:
        create_app_from_env()
    assert str(exc.value) == "Invalid configuration. Check SEARCH_API_API_KEYS."


async def test_ambiguous_headers_are_rejected(protected):
    response = await protected.get(
        "/search?q=john", headers=[("X-API-Key", "first-example"), ("X-API-Key", "wrong")]
    )
    assert response.status_code == 401


@pytest.mark.parametrize("path", ["/health", "/docs", "/redoc", "/openapi.json"])
async def test_public_paths_stay_open(protected, path):
    response = await protected.get(path)
    assert response.status_code == 200
    assert "first-example" not in response.text


async def test_empty_configuration_has_no_challenge_or_security_requirement(monkeypatch):
    monkeypatch.setenv("SEARCH_API_API_KEYS", "")
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    transport = httpx.ASGITransport(app=create_app_from_env())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        assert (await api.get("/search?q=ada")).status_code == 200
        spec = (await api.get("/openapi.json")).json()
        assert "securitySchemes" not in spec["components"]


async def test_key_checks_use_constant_time_comparison_without_disclosing_key_length(protected):
    with patch("hmac.compare_digest", wraps=hmac.compare_digest) as compare:
        await protected.get("/search?q=ada", headers={"X-API-Key": "first-example"})
    assert compare.call_count == 2  # A first-key match must still compare the second.
    assert all(len(left) == len(right) for (left, right), _ in compare.call_args_list)


async def test_a_post_checks_the_key_once(protected):
    with patch("hmac.compare_digest", wraps=hmac.compare_digest) as compare:
        response = await protected.post(
            "/clients",
            json={"first_name": "Ada", "last_name": "Lee", "email": "ada@example.com"},
            headers={"X-API-Key": "first-example"},
        )
    assert response.status_code == 201
    assert compare.call_count == 2  # One pass over the two configured keys.


@pytest.mark.parametrize(
    "body", [b"{" + b" " * 1_048_576, b"{", b"\xff"], ids=["oversized", "malformed", "not-utf8"]
)
async def test_the_key_is_checked_before_the_body_is_read(protected, body):
    response = await protected.post(
        "/clients", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "ApiKey"


async def _fingerprint_endpoint(scope, receive, send):
    """Stands in for a later stage, e.g. a per-key rate limit, that reads the key's identity."""
    fingerprint = getattr(Request(scope).state, API_KEY_FINGERPRINT, "none")
    await PlainTextResponse(fingerprint)(scope, receive, send)


async def test_an_accepted_key_leaves_a_stable_fingerprint_for_later_stages():
    keys = ("first-example", "second-example")
    guard = RequestGuard(_fingerprint_endpoint, api_keys=tuple(SecretStr(key) for key in keys))
    transport = httpx.ASGITransport(app=guard)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        seen = [(await api.get("/search", headers={"X-API-Key": key})).text for key in keys * 2]
    assert seen[:2] == seen[2:]  # Stable per key ...
    assert len(set(seen)) == 2  # ... and distinct between keys.
    assert all(key not in fingerprint for key in keys for fingerprint in seen)


async def test_keyless_mode_sets_no_fingerprint():
    transport = httpx.ASGITransport(app=RequestGuard(_fingerprint_endpoint, api_keys=()))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
        assert (await api.get("/search")).text == "none"


async def test_a_rejected_request_never_reads_the_body():
    async def receive():
        raise AssertionError("the body was read before authentication")

    sent = []

    async def send(message):
        sent.append(message)

    guard = RequestGuard(_fingerprint_endpoint, api_keys=(SecretStr("first-example"),))
    scope = {"type": "http", "method": "POST", "path": "/clients", "headers": []}
    await guard(scope, receive, send)
    assert sent[0]["status"] == 401


async def test_unlisted_paths_need_a_key_too(protected):
    assert (await protected.get("/unknown")).status_code == 401
    known = await protected.get("/unknown", headers={"X-API-Key": "first-example"})
    assert known.status_code == 404


async def test_swagger_assets_stay_open(protected):
    assert (await protected.get("/docs/assets/init.js")).status_code == 200


async def test_lifespan_events_pass_through_when_keys_are_configured():
    reached = []

    async def app(scope, receive, send):
        reached.append(scope["type"])

    async def unused(*_):
        raise AssertionError("the guard answered a lifespan event itself")

    await RequestGuard(app, api_keys=(SecretStr("first-example"),))(
        {"type": "lifespan"}, unused, unused
    )
    assert reached == ["lifespan"]
