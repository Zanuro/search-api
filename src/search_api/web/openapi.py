"""What `/docs` and `/openapi.json` say: description, tags, examples and error responses.

Examples are the brief's own cases from the golden dataset (`john_doe`, `jd_utility`); a unit test
keeps them equal. Error examples are the very `Problem` objects the handlers send.
"""

from typing import Final

from fastapi import FastAPI
from fastapi.openapi.models import Example
from pydantic import JsonValue

from search_api.web.problems import INVALID_REQUEST, PROBLEM_JSON, FieldError, Problem

API_TITLE: Final = "Nevis search API"
API_DESCRIPTION: Final = """\
Clients and their documents for wealth advisors, with search across both.

* Create a client, then attach documents to it; read them back by id.
* DELETE permanently removes the record. Deleting a client removes all their documents too.
* Ids are UUIDv4 strings; `created_at` is UTC ISO-8601. A malformed id is a `404`, like an unknown
  one.
* Use JSON for client and text creation. The file import route accepts multipart/form-data.
* Every error is `application/problem+json` (RFC 9457): `type`, `title`, `status`, `detail`, and for
  `422` an `errors` list of `{field, message}`. No stack traces.

Markdown reference with curl examples: `docs/api.md` in the repository.
"""

TAGS: Final = [
    {"name": "clients", "description": "Advisors' clients: name, email, description, links."},
    {"name": "documents", "description": "Documents filed under a client: title and content."},
    {"name": "health", "description": "Readiness: the API and its database."},
    {
        "name": "search",
        "description": "One search box over clients and documents: typed, explained hits.",
    },
]

# Golden dataset `john_doe` and `jd_utility` (evals/datasets/search_golden.json).
CLIENT_CREATE_EXAMPLE: Final[dict[str, JsonValue]] = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@neviswealth.com",
    "description": (
        "Senior partner at Nevis Wealth. "
        "Interested in sustainable equity funds and early retirement planning."
    ),
    "social_links": ["https://www.linkedin.com/in/john-doe-example"],
}
_BILL_ADDRESS: Final = (
    "Con Edison electricity utility bill for the service address 12 Main Street, New York, NY. "
)
_BILL_PAYMENT: Final = "Amount due $84.20 by 20 April 2024. Account holder: John Doe."
_BILL_SUMMARY: Final = _BILL_ADDRESS + _BILL_PAYMENT
DOCUMENT_CREATE_EXAMPLE: Final[dict[str, JsonValue]] = {
    "title": "Electricity bill March 2024",
    "content": f"{_BILL_ADDRESS}Billing period 1 March 2024 to 31 March 2024. {_BILL_PAYMENT}",
}
CLIENT_EXAMPLE: Final[dict[str, JsonValue]] = {
    "id": "3f6c2a8e-6d1b-4f0a-9c4e-2b7d5e8a1c90",
    **CLIENT_CREATE_EXAMPLE,
    "created_at": "2026-12-11T09:30:00.123456Z",
}
DOCUMENT_EXAMPLE: Final[dict[str, JsonValue]] = {
    "id": "8b1e4d2c-0f3a-4c6e-9a7b-5d2f1e0c3b48",
    "client_id": CLIENT_EXAMPLE["id"],
    **DOCUMENT_CREATE_EXAMPLE,
    "summary": _BILL_SUMMARY,
    "summary_source": "extractive",
    "tags": [],
    "created_at": "2026-12-11T09:31:00.654321Z",
}
INVALID_REQUEST_EXAMPLE: Final = INVALID_REQUEST.model_copy(
    update={
        "errors": [
            FieldError(field="first_name", message="Field required"),
            FieldError(
                field="email",
                message="Not a valid email address: An email address must have an @-sign.",
            ),
        ]
    }
)

# `GET /search?q=john`: John Doe's first name, then the electricity bill naming him.
SEARCH_HITS_EXAMPLE: Final[list[JsonValue]] = [
    {
        "type": "client",
        "score": 1.0,
        "matched_fields": ["first_name", "email"],
        "matched_terms": ["john"],
        "client": CLIENT_EXAMPLE,
    },
    {
        "type": "document",
        "score": 0.4,
        "matched_fields": ["content"],
        "matched_terms": ["john"],
        "highlight": "Amount due $84.20 by 20 April 2024. Account holder: <mark>John</mark> Doe.",
        "document": {
            "id": DOCUMENT_EXAMPLE["id"],
            "client_id": DOCUMENT_EXAMPLE["client_id"],
            "owner_name": "John Doe",
            "title": DOCUMENT_EXAMPLE["title"],
            "content_preview": DOCUMENT_CREATE_EXAMPLE["content"],
            "summary": _BILL_SUMMARY,
            "created_at": DOCUMENT_EXAMPLE["created_at"],
        },
    },
]
INVALID_QUERY_EXAMPLE: Final = INVALID_REQUEST.model_copy(
    update={"errors": [FieldError(field="q", message="Must not be blank")]}
)

# FastAPI's default 422 body (`{detail: [...]}`); this API never sends it.
_FRAMEWORK_VALIDATION_SCHEMAS: Final = ("HTTPValidationError", "ValidationError")


def request_examples(name: str, value: dict[str, JsonValue]) -> dict[str, Example]:
    """`openapi_examples` for a request `Body`: one named example."""
    return {name: Example(summary=name, value=value)}


def success_response(
    status: int, description: str, example: JsonValue
) -> dict[int | str, dict[str, object]]:
    return {
        status: {"description": description, "content": {"application/json": {"example": example}}}
    }


def paged_response(
    description: str, example: JsonValue, *, ranked: bool = False
) -> dict[int | str, dict[str, object]]:
    response = success_response(200, description, example)
    headers = {
        "X-Next-Cursor": {
            "description": "Pass as cursor on the same query. Absent on the last page.",
            "schema": {"type": "string"},
        }
    }
    if ranked:
        headers["X-Search-Window"] = {
            "description": "Most ranked hits any search pages through.",
            "schema": {"type": "integer"},
        }
        headers["X-Search-Degraded"] = {
            "description": (
                "`semantic` when the embedding model was unavailable: hits come from names, "
                "emails and keywords only, and documents score at most 0.4. Absent otherwise."
            ),
            "schema": {"type": "string", "enum": ["semantic"]},
        }
    response[200]["headers"] = headers
    return response


def problem_responses(*problems: Problem) -> dict[int | str, dict[str, object]]:
    """Error responses for a route; `finalize_openapi` serves them as problem+json."""
    return {
        problem.status: {
            "model": Problem,
            "description": problem.title,
            "content": {PROBLEM_JSON: {"example": problem.model_dump(exclude_none=True)}},
        }
        for problem in problems
    }


def install_openapi(app: FastAPI) -> None:
    """FastAPI's documented hook for a custom document: replace `app.openapi`.

    The default generator still runs (and caches); its result is finalized once.
    """
    default_openapi = app.openapi

    def openapi() -> dict[str, object]:
        return finalize_openapi(default_openapi())

    app.openapi = openapi


def finalize_openapi(document: dict[str, object]) -> dict[str, object]:
    """Errors as problem+json only; drop FastAPI's default 422 where no body is validated.

    FastAPI files a response `model` under the route's media type (`application/json`) and adds a
    `422` `HTTPValidationError` to every route with parameters, even `str` path ids that cannot
    fail. Both would misdescribe what the API sends.
    """
    for operation in _children(_child(document, "paths"), depth=2):
        responses = _child(operation, "responses")
        for status in [s for s in responses if s[0] in "45"]:
            content = _child(_child(responses, status), "content")
            as_json = _child(content, "application/json")
            if "HTTPValidationError" in str(as_json.get("schema")):
                del responses[status]
                continue
            content.pop("application/json", None)
            content[PROBLEM_JSON] = {**as_json, **_child(content, PROBLEM_JSON)}
    schemas = _child(_child(document, "components"), "schemas")
    for name in _FRAMEWORK_VALIDATION_SCHEMAS:
        schemas.pop(name, None)
    return document


def _child(node: dict[str, object], key: str) -> dict[str, object]:
    value = node.get(key)
    return value if isinstance(value, dict) else {}


def _children(node: dict[str, object], depth: int) -> list[dict[str, object]]:
    """The dict values `depth` levels down (paths → path items → operations)."""
    level = [node]
    for _ in range(depth):
        level = [value for parent in level for value in parent.values() if isinstance(value, dict)]
    return level
