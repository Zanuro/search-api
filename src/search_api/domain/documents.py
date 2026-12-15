"""Document request/response models and their field rules (PRD 001 § Implementation Contract)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from pydantic_core import PydanticCustomError

from search_api.domain.text import storable
from search_api.summaries import SummarySource, SummaryText, Tags

TITLE_MAX_CHARS = 300
CONTENT_MAX_CHARS = 100_000


def _check_not_blank(value: str) -> str:
    """Content is kept exactly as submitted, but must hold more than whitespace."""
    if not value.strip():
        raise PydanticCustomError("blank", "Must not be blank")
    return value


Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_MAX_CHARS),
    AfterValidator(storable),
]
Content = Annotated[
    str,
    StringConstraints(max_length=CONTENT_MAX_CHARS),
    AfterValidator(storable),
    AfterValidator(_check_not_blank),
]


class DocumentCreate(BaseModel):
    """Body of `POST /clients/{id}/documents`. Unknown fields are ignored (Pydantic default)."""

    title: Title
    content: Content


class FileText(DocumentCreate):
    """Files can contain more text than the original JSON request accepts."""

    pdf_page_starts: list[int] = Field(default_factory=list, exclude=True)
    content: Annotated[
        str,
        StringConstraints(max_length=400_000),
        AfterValidator(storable),
        AfterValidator(_check_not_blank),
    ]


class Document(FileText):
    """A stored document, as returned by the API."""

    id: UUID
    client_id: UUID
    created_at: datetime
    summary: SummaryText
    summary_source: SummarySource
    tags: Tags
