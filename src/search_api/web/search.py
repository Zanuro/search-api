"""`GET /search`. No business logic: validate the query parameters, call the service."""

from typing import Annotated

from fastapi import APIRouter, Query

from search_api.domain.search import LIMIT_DEFAULT, LIMIT_MAX, SearchHit, SearchText, SearchType
from search_api.search.service import SearchService
from search_api.web.openapi import (
    INVALID_QUERY_EXAMPLE,
    SEARCH_HITS_EXAMPLE,
    problem_responses,
    success_response,
)
from search_api.web.problems import DATABASE_UNAVAILABLE, INTERNAL_ERROR


def build_search_router(service: SearchService) -> APIRouter:
    router = APIRouter(tags=["search"])

    @router.get(
        "/search",
        response_model=list[SearchHit],
        summary="Search clients and documents",
        responses={
            **success_response(200, "Best first; `[]` when nothing matches.", SEARCH_HITS_EXAMPLE),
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
        type: Annotated[
            SearchType | None,
            Query(description="Only `client` or only `document` hits. Default: both."),
        ] = None,
        limit: Annotated[
            int, Query(ge=1, le=LIMIT_MAX, description=f"Most hits returned (1-{LIMIT_MAX}).")
        ] = LIMIT_DEFAULT,
    ) -> list[SearchHit]:
        """Clients and documents matching `q` in one list, best first, ignoring letter case and
        accents. Each hit has a `type` and says which fields matched.

        **Clients**: `1.0` the email, a name or the full name (either order) equals `q`; `0.8`
        every word of `q` is in a name or the email (`NevisWealth` finds
        `john.doe@neviswealth.com`); `0.5`-`0.7` a small typo in the full name or email
        (`Jon Doe`); `0.4` the description has every word of `q`.

        **Documents**: every word of `q` is in the title or the content (English stemming:
        `tables` finds `table`); title words weigh more. The best document scores `1.0`, the
        others their share of its relevance. Document hits carry `client_id`, the first 300
        characters of the content (`content_preview`) and a `highlight` snippet with the matched
        words in `<mark>` tags.

        Equal scores list clients first, then the newest."""
        return await service.search(q, type, limit)

    return router
