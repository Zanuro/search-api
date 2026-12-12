"""Client request/response models and their field rules (PRD 001 § Implementation Contract)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, Field, HttpUrl, StringConstraints, TypeAdapter
from pydantic_core import PydanticCustomError

from search_api.domain.text import storable

NAME_MAX_CHARS = 100
EMAIL_MAX_CHARS = 254
DESCRIPTION_MAX_CHARS = 2_000
SOCIAL_LINKS_MAX = 10
SOCIAL_LINK_MAX_CHARS = 2_048

_HTTP_URL = TypeAdapter(HttpUrl)


def _check_email(value: str) -> str:
    """Valid syntax (no DNS lookup); the submitted spelling is kept, not the normalised one."""
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError as exc:
        raise PydanticCustomError(
            "email", "Not a valid email address: {reason}", {"reason": str(exc)}
        ) from exc
    return value


def _check_http_url(value: str) -> str:
    """An http(s) URL; returned as submitted (HttpUrl would rewrite it, e.g. add a `/`)."""
    try:
        _HTTP_URL.validate_python(value)
    except ValueError as exc:
        raise PydanticCustomError("http_url", "Must be an http(s) URL") from exc
    return value


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_CHARS),
    AfterValidator(storable),
]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=EMAIL_MAX_CHARS),
    AfterValidator(_check_email),
]
SocialLink = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=SOCIAL_LINK_MAX_CHARS),
    AfterValidator(storable),
    AfterValidator(_check_http_url),
]


class ClientCreate(BaseModel):
    """Body of `POST /clients`. Unknown fields are ignored (Pydantic default)."""

    first_name: Name
    last_name: Name
    email: Email
    description: (
        Annotated[str, Field(max_length=DESCRIPTION_MAX_CHARS), AfterValidator(storable)] | None
    ) = None
    social_links: Annotated[list[SocialLink], Field(max_length=SOCIAL_LINKS_MAX)] = Field(
        default_factory=list
    )


class Client(ClientCreate):
    """A stored client, as returned by the API."""

    id: UUID
    created_at: datetime
