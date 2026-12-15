"""`GET /search` models: the validated query, retrieval candidates and the typed hits (D-010)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from pydantic_core import PydanticCustomError

from search_api.domain.clients import Client
from search_api.search.normalizer import QUERY_MAX_CHARS, normalize_query
from search_api.summaries import SummaryText

ClientField = Literal["first_name", "last_name", "email", "description"]
DocumentField = Literal["title", "content", "tags"]

# `type=` filter of `GET /search`: only clients or only documents.
SearchType = Literal["client", "document"]

LIMIT_DEFAULT = 20
LIMIT_MAX = 100

# Hits are response-only: their `type` default is always sent, so the schema marks it required
# (the union's discriminator).
_HIT_CONFIG = ConfigDict(json_schema_serialization_defaults_required=True)

# Document hits carry the start of the content, never the whole of it.
CONTENT_PREVIEW_CHARS = 300

# How a client matched, strongest first (D-006): the whole query equals the email, a name or the
# full name; every query term is in the name or email; a typo-tolerant trigram match on the full
# name or email words; words of the description only.
MatchTier = Literal["exact", "substring", "fuzzy", "description"]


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


class QueryExpansion(BaseModel):
    """One evidence phrase a purpose in the query stands for (concept map, D-005): `address
    proof` → `utility bill`. A document matches it when it holds the phrase's words next to each
    other and every word of the context."""

    model_config = ConfigDict(frozen=True)

    phrase: str = Field(description="Evidence words, matched as a phrase; reported when it hit.")
    context: str = Field(description="Query words outside the purpose, as typed; may be empty.")


class ClientCandidate(BaseModel):
    """A client a retrieval channel found: how it matched, and in which fields."""

    client: Client
    matched_fields: list[ClientField]
    tier: MatchTier
    similarity: Annotated[float, Field(ge=0, le=1)] = Field(
        default=0.0, description="Trigram similarity (0-1); orders fuzzy matches."
    )


class ClientHit(BaseModel):
    """One `/search` result for a client."""

    model_config = _HIT_CONFIG

    type: Literal["client"] = "client"
    score: Annotated[float, Field(ge=0, le=1, description="0-1, higher is better.")]
    matched_fields: list[ClientField]
    matched_terms: list[str] = Field(description="Query terms that matched.")
    client: Client

    @property
    def created_at(self) -> datetime:
        return self.client.created_at


class DocumentSummary(BaseModel):
    """A document as a search hit shows it: the content cut to a preview."""

    id: UUID
    client_id: UUID
    is_pdf: bool = Field(default=False, exclude=True)
    owner_name: str = Field(description="Display name only. Use client_id to identify the owner.")
    title: str
    summary: SummaryText
    content_preview: str = Field(
        max_length=CONTENT_PREVIEW_CHARS,
        description=f"The first {CONTENT_PREVIEW_CHARS} characters of the content.",
    )
    created_at: datetime


class DocumentCandidate(BaseModel):
    """A document a retrieval channel found: where it matched, how well, and a snippet."""

    document: DocumentSummary
    matched_fields: list[DocumentField]
    matched_terms: list[str] = Field(
        description="The query when it matched, then the concept-map phrases that matched."
    )
    ordinal: int | None = None
    rank: Annotated[float, Field(ge=0)] = Field(
        description="Channel relevance (lexical rank or nonnegative cosine similarity)."
    )
    highlight: str = Field(description="Snippet with the matched words in `<mark>` tags.")


class PdfSource(BaseModel):
    """Exact slice of extracted content. Offsets count Unicode code points, end exclusive."""

    page: int = Field(ge=1, description="Physical page number, starting at 1.")
    excerpt: str = Field(min_length=1, max_length=300)
    start: int = Field(ge=0)
    end: int = Field(gt=0)


class DocumentHit(BaseModel):
    """One `/search` result for a document."""

    model_config = _HIT_CONFIG

    type: Literal["document"] = "document"
    ordinal: int | None = Field(default=None, exclude=True)
    source: PdfSource | None = Field(default=None, exclude_if=lambda value: value is None)
    score: Annotated[float, Field(ge=0, le=1, description="0-1, higher is better.")]
    matched_fields: list[DocumentField]
    matched_terms: list[str] = Field(
        description=(
            "The query when the document holds its words, then the concept-map expansions that "
            "matched. Empty for semantic-only hits."
        )
    )
    highlight: str = Field(
        description=(
            "Plain-text snippet of the matching field; matched words are wrapped in `<mark>` and "
            "`</mark>`. Semantic-only snippets have no marks. Escape before rendering as HTML."
        )
    )
    document: DocumentSummary

    @property
    def created_at(self) -> datetime:
        return self.document.created_at


SearchHit = Annotated[ClientHit | DocumentHit, Field(discriminator="type")]
