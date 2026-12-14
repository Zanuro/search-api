"""Read-only reviewer scenarios. Fail with labels, never response values."""

from secrets import token_urlsafe
from time import perf_counter
from typing import Literal
from uuid import UUID

import httpx
import pytest
from pydantic import AliasPath, BaseModel, Field, SecretStr, TypeAdapter, ValidationError

from search_api.web.health import Health
from search_api.web.problems import PROBLEM_JSON, Problem


# Compare the wire values verbatim. The app's SummaryText strips whitespace.
class _Stored(BaseModel):
    id: UUID
    summary: str = Field(pattern=r"\S")


class _Preview(_Stored):
    title: str
    content_preview: str


class _DocumentHit(BaseModel):
    type: Literal["document"]
    matched_terms: list[str]
    document: _Preview


class _ClientHit(BaseModel):
    type: Literal["client"]
    email: str = Field(validation_alias=AliasPath("client", "email"))


_HITS = TypeAdapter(list[_DocumentHit | _ClientHit])


def _get(
    api: httpx.Client,
    label: str,
    path: str,
    *,
    expected: int = 200,
    key: SecretStr | None = None,
    query: str | None = None,
    limit: int | None = None,
) -> httpx.Response:
    params = {"q": query} if query else {}
    if limit is not None:
        params["limit"] = str(limit)
    try:
        response = api.get(
            path,
            params=params,
            headers={"X-API-Key": key.get_secret_value()} if key else None,
            follow_redirects=False,
            timeout=60,
        )
    except httpx.TimeoutException:
        failure = "timeout"
    except (httpx.RequestError, httpx.InvalidURL):
        failure = "request failed"
    else:
        if response.status_code == expected:
            return response
        failure = f"HTTP {response.status_code}"
    # Fail outside except so pytest cannot render a sensitive exception chain.
    pytest.fail(f"{label} - {failure}", pytrace=False)


def _json[T](label: str, response: httpx.Response, schema: TypeAdapter[T]) -> T:
    try:
        return schema.validate_json(response.content)
    except ValidationError:
        pass  # Leave the exception context before reporting the failure.
    pytest.fail(f"{label} - invalid response", pytrace=False)


def _grant(api: httpx.Client, key: SecretStr, label: str) -> tuple[_Preview, float]:
    start = perf_counter()
    response = _get(api, label, "/search", query="employee shares vesting", key=key)
    elapsed = perf_counter() - start
    hits = _json(label, response, _HITS)
    for hit in hits[:3]:
        if (
            isinstance(hit, _DocumentHit)
            and not hit.matched_terms
            and hit.document.title == "RSU grant letter"
            and hit.document.content_preview.startswith(
                "Restricted stock unit grant of 2,000 shares"
            )
        ):
            return hit.document, elapsed
    pytest.fail(f"{label} - grant missing from top three", pytrace=False)


def semantic(api: httpx.Client, key: SecretStr) -> tuple[float, float]:
    first, first_time = _grant(api, key, "semantic first")
    repeat, repeat_time = _grant(api, key, "semantic repeat")
    result = _get(api, "semantic document", f"/documents/{first.id}", key=key)
    stored = _json("semantic document", result, TypeAdapter(_Stored))
    if not first.id == repeat.id == stored.id:
        pytest.fail("semantic - document identity mismatch", pytrace=False)
    if not first.summary == repeat.summary == stored.summary:
        pytest.fail("semantic - summary mismatch", pytrace=False)
    return first_time, repeat_time


def challenge(api: httpx.Client, *, invalid: bool) -> None:
    label = "invalid key" if invalid else "missing key"
    key = SecretStr(token_urlsafe()) if invalid else None
    response = _get(api, label, "/search", query="NevisWealth", key=key, expected=401)
    if response.headers.get("www-authenticate") != "ApiKey":
        pytest.fail(f"{label} - missing challenge", pytrace=False)
    problem = _json(label, response, TypeAdapter(Problem))
    if response.headers.get("content-type") != PROBLEM_JSON or problem.status != 401:
        pytest.fail(f"{label} - expected 401 problem", pytrace=False)


def unrelated(api: httpx.Client, key: SecretStr) -> None:
    response = _get(api, "unrelated", "/search", query="quantum chromodynamics", key=key)
    if _json("unrelated", response, _HITS):
        pytest.fail("unrelated - expected empty results", pytrace=False)


def client(api: httpx.Client, key: SecretStr) -> None:
    response = _get(api, "client", "/search", query="NevisWealth", key=key)
    hits = _json("client", response, _HITS)
    if (
        not hits
        or not isinstance(hits[0], _ClientHit)
        or hits[0].email != "john.doe@neviswealth.com"
    ):
        pytest.fail("client - expected client missing from first place", pytrace=False)


def address(api: httpx.Client, key: SecretStr) -> None:
    response = _get(api, "address", "/search", query="address proof", limit=3, key=key)
    hits = _json("address", response, _HITS)
    if not any(
        isinstance(hit, _DocumentHit)
        and hit.document.title == "Electricity bill March 2024"
        and "utility bill" in hit.document.content_preview.lower()
        for hit in hits[:3]
    ):
        pytest.fail("address - bill missing from top three", pytrace=False)


def health(api: httpx.Client) -> None:
    _json("health", _get(api, "health", "/health"), TypeAdapter(Health))


class _SearchSecurity(BaseModel):
    scheme: dict[str, str] = Field(
        validation_alias=AliasPath("components", "securitySchemes", "ApiKey")
    )
    security: list[dict[str, list[str]]] = Field(
        validation_alias=AliasPath("paths", "/search", "get", "security")
    )


def swagger(api: httpx.Client) -> None:
    ui = _get(api, "Swagger", "/docs")
    if b"/openapi.json" not in ui.content:
        pytest.fail("Swagger - expected UI", pytrace=False)
    for label, name, mime, marker in [
        ("Swagger bundle", "swagger-ui-bundle.js", "javascript", b"SwaggerUIBundle"),
        ("Swagger CSS", "swagger-ui.css", "text/css", b".swagger-ui"),
        ("Swagger startup", "init.js", "javascript", b"/openapi.json"),
    ]:
        path = f"/docs/assets/{name}"
        if path not in ui.text:
            pytest.fail(f"{label} - missing local asset", pytrace=False)
        asset = _get(api, label, path)
        if mime not in asset.headers.get("content-type", "") or marker not in asset.content:
            pytest.fail(f"{label} - invalid asset", pytrace=False)
    response = _get(api, "Swagger schema", "/openapi.json")
    schema = _json("Swagger key scheme", response, TypeAdapter(_SearchSecurity))
    if schema.scheme != {
        "type": "apiKey",
        "name": "X-API-Key",
        "in": "header",
    } or schema.security != [{"ApiKey": []}]:
        pytest.fail("Swagger - expected search key scheme", pytrace=False)
