"""GET /clients/{id}: 200 with the stored client; 404 problem for unknown or malformed ids."""

from uuid import uuid4

import pytest

JOHN = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@neviswealth.com",
    "description": "Founder of NevisWealth",
    "social_links": ["https://linkedin.com/in/johndoe"],
}

NOT_FOUND = {
    "type": "about:blank",
    "title": "Client not found",
    "status": 404,
    "detail": "No client exists with this id.",
}


async def test_client_without_description_reads_back_an_empty_string(api):
    created = (await api.post("/clients", json={**JOHN, "description": None})).json()

    body = (await api.get(f"/clients/{created['id']}")).json()

    assert body["description"] == ""


async def test_existing_client_reads_back_exactly_as_created(api):
    created = (await api.post("/clients", json=JOHN)).json()

    response = await api.get(f"/clients/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.parametrize(
    "client_id",
    [str(uuid4()), "not-a-uuid", "12345", "' OR 1=1 --"],
    ids=["unknown-uuid", "word", "number", "sql-ish"],
)
async def test_unknown_or_malformed_id_is_a_404_problem(api, client_id):
    await api.post("/clients", json=JOHN)

    response = await api.get(f"/clients/{client_id}")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == NOT_FOUND
