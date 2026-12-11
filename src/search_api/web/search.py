"""`GET /search`. No business logic: validate `q`, call the service, return the hits."""

from typing import Annotated

from fastapi import APIRouter, Query

from search_api.domain.search import ClientHit, SearchText
from search_api.search.service import SearchService
from search_api.web.openapi import (
    INVALID_QUERY_EXAMPLE,
    SEARCH_HIT_EXAMPLE,
    problem_responses,
    success_response,
)
from search_api.web.problems import DATABASE_UNAVAILABLE, INTERNAL_ERROR


def build_search_router(service: SearchService) -> APIRouter:
    router = APIRouter(tags=["search"])

    @router.get(
        "/search",
        response_model=list[ClientHit],
        summary="Search clients",
        responses={
            **success_response(200, "Best first; `[]` when nothing matches.", [SEARCH_HIT_EXAMPLE]),
            **problem_responses(INVALID_QUERY_EXAMPLE, DATABASE_UNAVAILABLE, INTERNAL_ERROR),
        },
    )
    async def search(
        q: Annotated[
            SearchText,
            Query(
                description=(
                    "Search text. Trimmed and whitespace collapsed, then 1-200 characters."
                ),
                examples=["NevisWealth"],
            ),
        ],
    ) -> list[ClientHit]:
        """Clients whose first, last or full name, email (also its local part and domain as
        words: `NevisWealth` finds `john.doe@neviswealth.com`) or description contain `q`,
        ignoring letter case. Name and email matches rank above description-only matches; equal
        scores list the newest client first. At most 20 hits."""
        return await service.search(q)

    return router
