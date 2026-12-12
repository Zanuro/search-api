"""Client endpoints. No business logic: validate, call the service, shape the response."""

from typing import Annotated

from fastapi import APIRouter, Body, Response, status
from pydantic import SecretStr

from search_api.clients.service import ClientService
from search_api.domain.clients import Client, ClientCreate
from search_api.web.auth import data_router
from search_api.web.openapi import (
    CLIENT_CREATE_EXAMPLE,
    CLIENT_EXAMPLE,
    INVALID_REQUEST_EXAMPLE,
    problem_responses,
    request_examples,
    success_response,
)
from search_api.web.problems import (
    BAD_BODY,
    BODY_TOO_LARGE,
    CLIENT_NOT_FOUND,
    DATABASE_UNAVAILABLE,
    DUPLICATE_EMAIL,
    INTERNAL_ERROR,
)


def build_clients_router(service: ClientService, api_keys: tuple[SecretStr, ...]) -> APIRouter:
    router = data_router("clients", api_keys)

    @router.post(
        "/clients",
        status_code=status.HTTP_201_CREATED,
        response_model=Client,
        summary="Create a client",
        responses={
            **success_response(201, "Created; `Location: /clients/{id}`.", CLIENT_EXAMPLE),
            **problem_responses(
                DUPLICATE_EMAIL,
                INVALID_REQUEST_EXAMPLE,
                BAD_BODY,
                BODY_TOO_LARGE,
                DATABASE_UNAVAILABLE,
                INTERNAL_ERROR,
            ),
        },
    )
    async def create_client(
        body: Annotated[
            ClientCreate, Body(openapi_examples=request_examples("john_doe", CLIENT_CREATE_EXAMPLE))
        ],
        response: Response,
    ) -> Client:
        """`first_name`, `last_name` (trimmed, 1-100 chars) and `email` are required. `email` must
        be unique ignoring case and is returned as submitted. `description` ≤ 2,000 chars,
        omitted or `null` → `""`. `social_links` ≤ 10 non-blank strings (trimmed, ≤ 2,048 chars),
        omitted or `null` → `[]`."""
        client = await service.create(body)
        response.headers["Location"] = f"/clients/{client.id}"
        return client

    # `str`, not `UUID`: a malformed id is a 404 (no such client), not a 422.
    @router.get(
        "/clients/{client_id}",
        response_model=Client,
        summary="Get a client",
        responses={
            **success_response(200, "The client.", CLIENT_EXAMPLE),
            **problem_responses(CLIENT_NOT_FOUND, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def get_client(client_id: str) -> Client:
        """An unknown or malformed id is a `404`."""
        return await service.get(client_id)

    @router.delete(
        "/clients/{client_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        summary="Delete a client and all their documents and search index entries.",
        responses={
            204: {"description": "Deleted. No response body."},
            **problem_responses(CLIENT_NOT_FOUND, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def delete_client(client_id: str) -> Response:
        """Deletion is permanent. A missing, malformed or previously deleted id returns 404."""
        await service.delete(client_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
