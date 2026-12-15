"""A database error that is not an outage is a generic 500, not a retryable 503 (D-058)."""

import logging
from collections.abc import AsyncIterator, Sequence
from uuid import UUID

import httpx
import psycopg
import pytest

from search_api.domain.search import DocumentCandidate, QueryExpansion
from tests.unit.wiring import make_app

JOHN = {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
MEMO = {"title": "Memo", "content": "Quarterly review notes."}
# What psycopg puts in an error message: the statement and the row values it rejected.
SQL_ERROR = 'column "search_tsv" does not exist\nLINE 1: SELECT d.id FROM documents WHERE john.doe'


class BrokenDocumentRepository:
    """Fake for a document table whose SQL fails (schema drift, bad data), not an outage."""

    async def add(self, document, chunks=()):
        raise psycopg.errors.DataException(SQL_ERROR)

    async def delete(self, document_id):
        raise psycopg.errors.UndefinedColumn(SQL_ERROR)

    async def get(self, document_id):
        raise psycopg.errors.UndefinedColumn(SQL_ERROR)

    async def count(self):
        return 0  # Counting works; the insert is what the database rejects.

    async def list_for_client(self, client_id, limit=20, after=None):
        raise psycopg.errors.UndefinedColumn(SQL_ERROR)


class BrokenDocumentCandidates:
    def pdf_texts(self, ids):
        raise AssertionError("No PDF matches expected")

    async def nearest(self, vector, limit, *, owners=None, years=()) -> list[DocumentCandidate]:
        raise psycopg.errors.UndefinedColumn(SQL_ERROR)

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        raise psycopg.errors.UndefinedColumn(SQL_ERROR)


@pytest.fixture
async def broken_api() -> AsyncIterator[httpx.AsyncClient]:
    app = make_app(
        document_repository=BrokenDocumentRepository(),
        document_candidates=BrokenDocumentCandidates(),
    )
    # The server re-raises after answering (so it gets logged); the client must not.
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.parametrize(
    ("method", "path", "error"),
    [
        ("POST", "/clients/{john_id}/documents", "DataException"),
        ("GET", "/documents/5f0c6f0e-8f2e-4a8e-9a7e-2b8f3f2f9c11", "UndefinedColumn"),
        ("GET", "/search?q=quarterly&type=document", "UndefinedColumn"),
    ],
    ids=["create", "read", "search"],
)
async def test_database_bug_is_a_generic_500_logged_with_its_type(
    broken_api, caplog, method, path, error
):
    john_id = (await broken_api.post("/clients", json=JOHN)).json()["id"]
    caplog.set_level(logging.ERROR, logger="search_api")

    response = await broken_api.request(
        method, path.format(john_id=john_id), json=MEMO if method == "POST" else None
    )

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Internal server error"
    assert "Retry-After" not in response.headers
    for leaked in ("SELECT", "search_tsv", "john.doe", "Traceback"):
        assert leaked not in response.text
    assert f"unexpected {error} during {method} " in caplog.text
    assert "john.doe" not in caplog.text
