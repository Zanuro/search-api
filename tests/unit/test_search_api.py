"""GET /search over clients: the brief's NevisWealth example, `q` validation, odd input."""

import httpx
import pytest

from search_api.domain.errors import DatabaseUnavailable
from search_api.domain.search import ClientCandidate
from tests.unit.wiring import make_app

JOHN = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@neviswealth.com",
    "description": "Senior partner at Nevis Wealth.",
}
JANE = {"first_name": "Jane", "last_name": "Doe", "email": "jane.d@outlook.com"}
SOFIA = {
    "first_name": "Sofia",
    "last_name": "Rossi",
    "email": "sofia.rossi@rossiwines.it",
    "description": "Inherited a vineyard business.",
}
INVALID_REQUEST = {
    "type": "about:blank",
    "title": "Invalid request",
    "status": 422,
    "detail": "The request has invalid or missing fields.",
}


@pytest.fixture
async def seeded(api) -> dict[str, dict]:
    created = {}
    for key, payload in {"john": JOHN, "jane": JANE, "sofia": SOFIA}.items():
        created[key] = (await api.post("/clients", json=payload)).json()
    return created


async def test_company_name_finds_the_client_by_email_domain(api, seeded):
    response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == 200
    [hit] = response.json()
    assert hit["type"] == "client"
    assert hit["client"] == seeded["john"]
    assert "email" in hit["matched_fields"]
    assert hit["matched_terms"] == ["NevisWealth"]
    assert 0 < hit["score"] <= 1


async def test_query_is_trimmed_and_case_insensitive(api, seeded):
    response = await api.get("/search", params={"q": "  VINEYARD \t"})

    assert [hit["client"]["id"] for hit in response.json()] == [seeded["sofia"]["id"]]
    assert response.json()[0]["matched_terms"] == ["VINEYARD"]


async def test_name_matches_rank_above_description_matches(api, seeded):
    # `doe` is John's and Jane's last name; "Nevis Wealth" is not in a name, only described.
    await api.post(
        "/clients",
        json={
            "first_name": "Ann",
            "last_name": "Lee",
            "email": "ann@example.com",
            "description": "Neighbour of the Doe family.",
        },
    )

    hits = (await api.get("/search", params={"q": "doe"})).json()

    assert [hit["client"]["first_name"] for hit in hits][-1] == "Ann"
    assert hits[-1]["matched_fields"] == ["description"]
    assert hits[0]["score"] > hits[-1]["score"]


async def test_unrelated_query_returns_an_empty_list(api, seeded):
    response = await api.get("/search", params={"q": "quantum chromodynamics"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({}, "Field required"),
        ({"q": ""}, "Must not be blank"),
        ({"q": "   \t "}, "Must not be blank"),
        ({"q": "\x00\x07"}, "Must not be blank"),
        ({"q": "x" * 201}, "Must be at most 200 characters after trimming"),
    ],
    ids=["missing", "empty", "blank", "control-characters-only", "too-long"],
)
async def test_missing_blank_or_overlong_query_is_a_422_problem(api, params, message):
    response = await api.get("/search", params=params)

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {**INVALID_REQUEST, "errors": [{"field": "q", "message": message}]}


async def test_length_is_counted_after_trimming_and_collapsing(api, seeded):
    padded = "  " + "x " * 100 + "  "  # 204 characters typed, 199 after collapsing

    response = await api.get("/search", params={"q": padded})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "query",
    [
        "'",
        '"',
        "%",
        "_",
        "%%",
        "\\",
        "@",
        ".",
        "😀",
        "' OR '1'='1",
        "'; DROP TABLE clients; --",
        "\x00%",
        "doe\x00",
        "*",
        "a:b & !c | d",
    ],
)
async def test_odd_input_never_fails_and_never_matches_everything(api, seeded, query):
    response = await api.get("/search", params={"q": query})

    assert response.status_code == 200
    assert len(response.json()) < len(seeded)


class UnavailableClientCandidates:
    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        raise DatabaseUnavailable


async def test_database_outage_is_a_503_problem():
    app = make_app(client_candidates=UnavailableClientCandidates())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as api:
        response = await api.get("/search", params={"q": "NevisWealth"})

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Service unavailable"
