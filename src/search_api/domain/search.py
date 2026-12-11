"""`GET /search` models: the validated query, retrieval candidates and the typed hits (D-010)."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

from search_api.domain.clients import Client
from search_api.search.normalizer import QUERY_MAX_CHARS, normalize_query

ClientField = Literal["first_name", "last_name", "email", "description"]


def _check_query(raw: str) -> str:
    """Normalised (trimmed, whitespace collapsed), then 1-200 characters."""
    query = normalize_query(raw)
    if not query:
        raise PydanticCustomError("query_blank", "Must not be blank")
    if len(query) > QUERY_MAX_CHARS:
        raise PydanticCustomError(
            "query_too_long",
            "Must be at most {max} characters after trimming",
            {"max": QUERY_MAX_CHARS},
        )
    return query


SearchText = Annotated[str, AfterValidator(_check_query)]


class ClientCandidate(BaseModel):
    """A client a retrieval channel found, and the fields the query matched in."""

    client: Client
    matched_fields: list[ClientField]


class ClientHit(BaseModel):
    """One `/search` result for a client."""

    type: Literal["client"] = "client"
    score: Annotated[float, Field(ge=0, le=1, description="0-1, higher is better.")]
    matched_fields: list[ClientField]
    matched_terms: list[str] = Field(description="Query terms that matched.")
    client: Client
