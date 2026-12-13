"""`/docs` and `/openapi.json` explain the API on their own (PRD 001 story 14, TASK-004).

A reviewer opening Swagger UI should see every endpoint with an example and every error it can
answer, in the problem+json shape the API really sends.
"""

import json
from pathlib import Path

import pytest
from openapi_spec_validator import validate

GOLDEN = Path(__file__).parents[2] / "evals" / "datasets" / "search_golden.json"

# Every endpoint and the error statuses it can really answer (500 is possible everywhere).
EXPECTED_ERRORS = {
    ("post", "/clients/{client_id}/documents/upload"): {
        "404",
        "400",
        "409",
        "413",
        "415",
        "422",
        "500",
        "503",
    },
    ("get", "/documents/{document_id}/status"): {"404", "500", "503"},
    ("delete", "/clients/{client_id}"): {"404", "500", "503"},
    ("delete", "/documents/{document_id}"): {"404", "500", "503"},
    ("post", "/clients"): {"409", "400", "413", "422", "500", "503"},
    ("get", "/clients/{client_id}"): {"404", "500", "503"},
    ("post", "/clients/{client_id}/documents"): {"404", "409", "400", "413", "422", "500", "503"},
    ("get", "/clients/{client_id}/documents"): {"404", "422", "500", "503"},
    ("get", "/documents/{document_id}"): {"404", "500", "503"},
    ("get", "/health"): {"500", "503"},
    ("get", "/search"): {"422", "500", "503"},
}


@pytest.fixture
async def spec(api) -> dict:
    response = await api.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def _operation(spec: dict, method: str, path: str) -> dict:
    return spec["paths"][path][method]


def _success(operation: dict) -> dict:
    return next(body for status, body in operation["responses"].items() if status.startswith("2"))


async def test_openapi_document_is_valid_openapi_3_1(spec):
    assert spec["openapi"].startswith("3.1")
    validate(spec)


async def test_openapi_describes_the_service(spec):
    info = spec["info"]
    assert info["title"] == "Nevis search API"
    assert "problem+json" in info["description"]
    assert {tag["name"] for tag in spec["tags"]} == {"clients", "documents", "health", "search"}
    assert all(tag["description"] for tag in spec["tags"])


async def test_openapi_lists_exactly_the_endpoints(spec):
    operations = {(method, path) for path, methods in spec["paths"].items() for method in methods}
    assert operations == set(EXPECTED_ERRORS)


@pytest.mark.parametrize(("method", "path"), sorted(EXPECTED_ERRORS))
async def test_each_endpoint_declares_its_errors_as_problem_json(spec, method, path):
    operation = _operation(spec, method, path)
    errors = {status for status in operation["responses"] if status[0] in "45"}

    assert errors == EXPECTED_ERRORS[(method, path)]
    for status in errors:
        content = operation["responses"][status]["content"]
        assert set(content) == {"application/problem+json"}, status
        assert content["application/problem+json"]["schema"] == {
            "$ref": "#/components/schemas/Problem"
        }
        assert content["application/problem+json"]["example"]["status"] == int(status)


@pytest.mark.parametrize(("method", "path"), sorted(EXPECTED_ERRORS))
async def test_each_endpoint_has_a_summary_tag_and_success_example(spec, method, path):
    operation = _operation(spec, method, path)

    assert operation["summary"]
    assert operation["tags"]
    if method == "delete":
        assert "content" not in operation["responses"]["204"]
        assert "requestBody" not in operation
        return
    assert "example" in _success(operation)["content"]["application/json"]


async def test_search_documents_the_typed_hits_and_the_query_rules(spec):
    operation = _operation(spec, "get", "/search")
    items = _success(operation)["content"]["application/json"]["schema"]["items"]
    hits = {
        kind: spec["components"]["schemas"][ref.rsplit("/", 1)[-1]]
        for kind, ref in items["discriminator"]["mapping"].items()
    }
    params = {param["name"]: param for param in operation["parameters"]}

    assert items["discriminator"]["propertyName"] == "type"
    assert set(hits) == {"client", "document"}
    assert set(hits["client"]["required"]) >= {"type", "score", "matched_fields", "client"}
    assert set(hits["document"]["required"]) >= {"type", "score", "highlight", "document"}
    assert hits["document"]["properties"]["type"]["const"] == "document"
    assert params["q"]["required"] is True
    assert "200" in params["q"]["description"]
    assert (
        params["limit"]["schema"] | {"minimum": 1, "maximum": 100, "default": 20}
        == (params["limit"]["schema"])
    )
    example = _success(operation)["content"]["application/json"]["example"]
    assert [hit["type"] for hit in example] == ["client", "document"]
    assert example[0]["client"]["email"] == "john.doe@neviswealth.com"
    assert "content" not in example[1]["document"]


async def test_swagger_offers_both_assignment_searches(spec):
    operation = _operation(spec, "get", "/search")
    query = next(p for p in operation["parameters"] if p["name"] == "q")

    assert {e["value"] for e in query["examples"].values()} >= {"NevisWealth", "address proof"}


async def test_search_documents_the_degraded_header(spec):
    headers = _success(_operation(spec, "get", "/search"))["headers"]

    assert "semantic" in headers["X-Search-Degraded"]["description"]
    assert headers["X-Search-Degraded"]["schema"] == {"type": "string", "enum": ["semantic"]}
    documents = _success(_operation(spec, "get", "/clients/{client_id}/documents"))["headers"]
    assert "X-Search-Degraded" not in documents


def test_document_hit_summary_has_no_full_content(spec):
    summary = spec["components"]["schemas"]["DocumentSummary"]

    assert "content" not in summary["properties"]
    assert summary["properties"]["content_preview"]["maxLength"] == 300


async def test_client_schemas_match_the_brief_field_shapes(spec):
    schemas = spec["components"]["schemas"]
    request, client = schemas["ClientCreate"]["properties"], schemas["Client"]["properties"]

    assert request["email"]["format"] == client["email"]["format"] == "email"
    assert {"type": "null"} in request["social_links"]["anyOf"]
    links = next(s for s in request["social_links"]["anyOf"] if s.get("type") == "array")
    assert (links["maxItems"], links["items"]["minLength"]) == (10, 1)
    assert client["social_links"]["type"] == "array"
    assert {"type": "null"} in request["description"]["anyOf"]
    assert client["description"]["type"] == "string"


async def test_framework_validation_error_schema_is_not_advertised(spec):
    # Every 422 is our problem+json; FastAPI's default {detail: [...]} shape is never sent.
    assert "HTTPValidationError" not in spec["components"]["schemas"]
    assert "ValidationError" not in spec["components"]["schemas"]


async def test_request_examples_are_the_brief_examples_from_the_golden_dataset(spec):
    golden = json.loads(GOLDEN.read_text())
    john = next(c for c in golden["clients"] if c["key"] == "john_doe")
    bill = next(d for d in golden["documents"] if d["key"] == "jd_utility")

    client_example = _request_example(_operation(spec, "post", "/clients"), "john_doe")
    document_example = _request_example(
        _operation(spec, "post", "/clients/{client_id}/documents"), "jd_utility"
    )

    assert client_example == {k: v for k, v in john.items() if k != "key"}
    assert document_example == {"title": bill["title"], "content": bill["content"]}


def _request_example(operation: dict, name: str) -> dict:
    return operation["requestBody"]["content"]["application/json"]["examples"][name]["value"]


async def test_swagger_ui_is_served(api):
    response = await api.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text
    assert 'href="/openapi.json"' in response.text
    assert "https://" not in response.text
    for name, mime, marker in [
        ("swagger-ui-bundle.js", "javascript", b"SwaggerUIBundle"),
        ("swagger-ui.css", "text/css", b".swagger-ui"),
        ("init.js", "javascript", b"/openapi.json"),
    ]:
        path = f"/docs/assets/{name}"
        assert f'"{path}"' in response.text
        asset = await api.get(path)
        assert asset.status_code == 200
        assert mime in asset.headers["content-type"]
        assert marker in asset.content


async def test_swagger_document_and_search_examples_show_the_stored_summary(api, spec):
    operation = _operation(spec, "post", "/clients/{client_id}/documents")
    example = _success(operation)["content"]["application/json"]["example"]
    client = _request_example(_operation(spec, "post", "/clients"), "john_doe")
    owner = (await api.post("/clients", json=client)).json()["id"]
    created = (
        await api.post(
            f"/clients/{owner}/documents", json=_request_example(operation, "jd_utility")
        )
    ).json()

    search = _success(_operation(spec, "get", "/search"))["content"]["application/json"]["example"]
    for field in ("summary", "summary_source", "tags"):
        assert example[field] == created[field]
    assert search[1]["document"]["summary"] == example["summary"]
