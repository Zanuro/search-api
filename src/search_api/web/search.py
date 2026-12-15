"""`GET /search`. No business logic: validate the query parameters, call the service."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import SecretStr

from search_api.domain.search import LIMIT_DEFAULT, LIMIT_MAX, SearchHit, SearchText, SearchType
from search_api.search.service import SEARCH_WINDOW, SearchService
from search_api.web.auth import data_router
from search_api.web.openapi import (
    INVALID_QUERY_EXAMPLE,
    SEARCH_HITS_EXAMPLE,
    paged_response,
    problem_responses,
)
from search_api.web.problems import DATABASE_UNAVAILABLE, INTERNAL_ERROR


def build_search_router(service: SearchService, api_keys: tuple[SecretStr, ...]) -> APIRouter:
    router = data_router("search", api_keys)

    @router.get(
        "/search",
        response_model=list[SearchHit],
        summary="Search clients and documents",
        responses={
            **paged_response(
                "Best first; `[]` when nothing matches.", SEARCH_HITS_EXAMPLE, ranked=True
            ),
            **problem_responses(INVALID_QUERY_EXAMPLE, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def search(
        response: Response,
        q: Annotated[
            SearchText,
            Query(
                description=(
                    "Search text. Trimmed and whitespace collapsed, then 1-200 characters."
                ),
                openapi_examples={
                    "domain": {"summary": "Find John Doe by email domain", "value": "NevisWealth"},
                    "evidence": {"summary": "Find a utility bill", "value": "address proof"},
                },
            ),
        ],
        type: Annotated[
            SearchType | None,
            Query(description="Only `client` or only `document` hits. Default: both."),
        ] = None,
        client_id: Annotated[
            UUID | None,
            Query(description="Search only this client's documents. Omit type or use document."),
        ] = None,
        limit: Annotated[
            int, Query(ge=1, le=LIMIT_MAX, description=f"Most hits returned (1-{LIMIT_MAX}).")
        ] = LIMIT_DEFAULT,
        mode: Annotated[
            Literal["hybrid", "keyword"],
            Query(description="Keyword keeps purpose expansion and skips passage embeddings."),
        ] = "hybrid",
        cursor: Annotated[str | None, Query(min_length=1, max_length=512)] = None,
    ) -> list[SearchHit]:
        """Clients and documents matching `q` in one list, best first, ignoring letter case and
        accents. Each hit has a `type` and says which fields matched.

        **Clients**: `1.0` the email, a name or the full name (either order) equals `q`; `0.8`
        every word of `q` starts a word in a name or the email (`NevisWealth` finds
        `john.doe@neviswealth.com`); `0.5`-`0.7` a small typo in the full name or email
        (`Jon Doe`); `0.4` the description has every word of `q`. An exact email or multiword
        name match hides clients that match only by typo similarity.

        **Documents** use English full-text search (title weighted higher), wealth/KYC
        expansion and semantic passage matches. Reciprocal rank fusion combines the two lists.
        The best document scores 0.7 with agreement and 0.4 when no document appears in both,
        so a client whose name or email matches (`0.8`, `1.0`) always lists above documents.
        Hits include a 300-character preview and a snippet. Semantic-only hits show the closest
        passage, with empty `matched_terms`. When the embedding model is unavailable, search
        still answers from names, emails and keywords and sets `X-Search-Degraded: semantic`.
        Client-only search skips the model.

        Equal scores list clients first, then the newest."""
        if client_id is not None and type == "client":
            raise RequestValidationError(
                [
                    {
                        "type": "value_error",
                        "loc": ("query", "client_id"),
                        "msg": "Use client_id for documents only.",
                    }
                ]
            )
        page = await service.search(
            q, type, limit, cursor, semantic=mode == "hybrid", client_id=client_id
        )
        if page.cursor:
            response.headers["X-Next-Cursor"] = page.cursor
        response.headers["X-Search-Window"] = str(SEARCH_WINDOW)
        if page.degraded:
            response.headers["X-Search-Degraded"] = "semantic"
        return page.items

    return router
