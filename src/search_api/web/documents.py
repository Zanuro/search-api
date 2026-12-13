"""Document endpoints. No business logic: validate, call the service, shape the response."""

from typing import Annotated

from fastapi import APIRouter, Body, Query, Response, status
from pydantic import SecretStr

from search_api.documents.service import DocumentService
from search_api.domain.documents import Document, DocumentCreate
from search_api.web.auth import data_router
from search_api.web.openapi import (
    DOCUMENT_CREATE_EXAMPLE,
    DOCUMENT_EXAMPLE,
    INVALID_REQUEST_EXAMPLE,
    paged_response,
    problem_responses,
    request_examples,
    success_response,
)
from search_api.web.problems import (
    BAD_BODY,
    BODY_TOO_LARGE,
    CLIENT_NOT_FOUND,
    DATABASE_UNAVAILABLE,
    DOCUMENT_LIMIT,
    DOCUMENT_NOT_FOUND,
    INTERNAL_ERROR,
)


def build_documents_router(service: DocumentService, api_keys: tuple[SecretStr, ...]) -> APIRouter:
    router = data_router("documents", api_keys)

    # Ids are `str`, not `UUID`: a malformed id is a 404 (no such resource), not a 422.
    @router.post(
        "/clients/{client_id}/documents",
        status_code=status.HTTP_201_CREATED,
        response_model=Document,
        summary="Add a document to a client",
        description=(
            "Use fictional data in the shared demo. With hosted summaries enabled, "
            "the API sends up to 12,000 characters of document text to Groq by default."
        ),
        responses={
            **success_response(201, "Created; `Location: /documents/{id}`.", DOCUMENT_EXAMPLE),
            **problem_responses(
                CLIENT_NOT_FOUND,
                DOCUMENT_LIMIT,
                INVALID_REQUEST_EXAMPLE,
                BAD_BODY,
                BODY_TOO_LARGE,
                DATABASE_UNAVAILABLE,
                INTERNAL_ERROR,
            ),
        },
    )
    async def create_document(
        client_id: str,
        body: Annotated[
            DocumentCreate,
            Body(openapi_examples=request_examples("jd_utility", DOCUMENT_CREATE_EXAMPLE)),
        ],
        response: Response,
    ) -> Document:
        """`title` is trimmed, 1-300 chars. `content` must not be blank, ≤ 100,000 chars, and is
        stored exactly as sent. An unknown or malformed client id is a `404`. When the
        workspace already stores `SEARCH_API_MAX_DOCUMENTS` documents (500 by default), the
        upload is a `409` until one is deleted."""
        document = await service.create(client_id, body)
        response.headers["Location"] = f"/documents/{document.id}"
        return document

    @router.get(
        "/documents/{document_id}",
        response_model=Document,
        summary="Get a document",
        responses={
            **success_response(200, "The document.", DOCUMENT_EXAMPLE),
            **problem_responses(DOCUMENT_NOT_FOUND, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def get_document(document_id: str) -> Document:
        """An unknown or malformed id is a `404`."""
        return await service.get(document_id)

    @router.get(
        "/clients/{client_id}/documents",
        response_model=list[Document],
        summary="List a client's documents",
        responses={
            **paged_response("Newest first; `[]` when none.", [DOCUMENT_EXAMPLE]),
            **problem_responses(
                CLIENT_NOT_FOUND, INVALID_REQUEST_EXAMPLE, DATABASE_UNAVAILABLE, INTERNAL_ERROR
            ),
        },
    )
    async def list_client_documents(
        client_id: str,
        response: Response,
        limit: Annotated[int, Query(ge=1, le=50)] = 20,
        cursor: Annotated[str | None, Query(min_length=1, max_length=512)] = None,
    ) -> list[Document]:
        """Newest first (`created_at` descending). An unknown or malformed client id is a
        `404`."""
        page = await service.list_for_client(client_id, limit, cursor)
        if page.cursor:
            response.headers["X-Next-Cursor"] = page.cursor
        return page.items

    @router.delete(
        "/documents/{document_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        summary="Delete a document and its index entries or cancel a file import.",
        responses={
            204: {"description": "Deleted. No response body."},
            **problem_responses(DOCUMENT_NOT_FOUND, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def delete_document(document_id: str) -> Response:
        """Deletion is permanent. A missing, malformed or previously deleted id returns 404."""
        await service.delete(document_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
