"""GET /documents/{id} and GET /clients/{id}/documents (newest first); 404 problems."""

from uuid import uuid4

import pytest

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
JANE = {"first_name": "Jane", "last_name": "Roe", "email": "jane.roe@example.com"}

DOCUMENT_NOT_FOUND = {
    "type": "about:blank",
    "title": "Document not found",
    "status": 404,
    "detail": "No document exists with this id.",
}
CLIENT_NOT_FOUND = {
    "type": "about:blank",
    "title": "Client not found",
    "status": 404,
    "detail": "No client exists with this id.",
}

MALFORMED_OR_UNKNOWN_IDS = pytest.mark.parametrize(
    "unknown_id",
    [str(uuid4()), "not-a-uuid", "' OR 1=1 --"],
    ids=["unknown-uuid", "word", "sql-ish"],
)


async def create_client(api, payload) -> str:
    return (await api.post("/clients", json=payload)).json()["id"]


async def create_document(api, client_id: str, title: str) -> dict:
    payload = {"title": title, "content": f"Content of {title}."}
    return (await api.post(f"/clients/{client_id}/documents", json=payload)).json()


async def test_existing_document_reads_back_exactly_as_created(api):
    john_id = await create_client(api, JOHN)
    created = await create_document(api, john_id, "Passport")

    response = await api.get(f"/documents/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@MALFORMED_OR_UNKNOWN_IDS
async def test_unknown_or_malformed_document_id_is_a_404_problem(api, unknown_id):
    john_id = await create_client(api, JOHN)
    await create_document(api, john_id, "Passport")

    response = await api.get(f"/documents/{unknown_id}")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == DOCUMENT_NOT_FOUND


async def test_client_documents_are_listed_newest_first_and_only_their_own(api):
    john_id = await create_client(api, JOHN)
    jane_id = await create_client(api, JANE)
    passport = await create_document(api, john_id, "Passport")
    await create_document(api, jane_id, "Jane's tax return")
    bill = await create_document(api, john_id, "Utility bill")

    response = await api.get(f"/clients/{john_id}/documents")

    assert response.status_code == 200
    assert response.json() == [bill, passport]


async def test_client_without_documents_has_an_empty_list(api):
    john_id = await create_client(api, JOHN)

    response = await api.get(f"/clients/{john_id}/documents")

    assert response.status_code == 200
    assert response.json() == []


@MALFORMED_OR_UNKNOWN_IDS
async def test_listing_documents_of_an_unknown_or_malformed_client_is_a_404_problem(
    api, unknown_id
):
    response = await api.get(f"/clients/{unknown_id}/documents")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == CLIENT_NOT_FOUND
