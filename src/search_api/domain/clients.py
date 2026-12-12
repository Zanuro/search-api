"""Client request/response models and their field rules (PRD 001 § Implementation Contract)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, BeforeValidator, Field, StringConstraints
from pydantic_core import PydanticCustomError

from search_api.domain.text import storable

NAME_MAX_CHARS = 100
EMAIL_MAX_CHARS = 254
DESCRIPTION_MAX_CHARS = 2_000
SOCIAL_LINKS_MAX = 10
SOCIAL_LINK_MAX_CHARS = 2_048


def _check_email(value: str) -> str:
    """Valid syntax (no DNS lookup); the submitted spelling is kept, not the normalised one."""
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError as exc:
        raise PydanticCustomError(
            "email", "Not a valid email address: {reason}", {"reason": str(exc)}
        ) from exc
    return value


def _none_as_empty_text(value: object) -> object:
    return "" if value is None else value


def _none_as_empty_list(value: object) -> object:
    return [] if value is None else value


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=NAME_MAX_CHARS),
    AfterValidator(storable),
]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=EMAIL_MAX_CHARS),
    AfterValidator(_check_email),
    Field(json_schema_extra={"format": "email"}),
]
_DescriptionText = Annotated[str, Field(max_length=DESCRIPTION_MAX_CHARS), AfterValidator(storable)]
# D-068: the brief types `description` as a string. Omitted, `null` (and NULL rows stored before
# D-068) all read as "".
Description = Annotated[
    _DescriptionText,
    BeforeValidator(_none_as_empty_text, json_schema_input_type=_DescriptionText | None),
]
# Any non-blank text: the brief types links as plain strings (`@jd`, `linkedin.com/in/jd`).
SocialLink = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=SOCIAL_LINK_MAX_CHARS),
    AfterValidator(storable),
]
_SocialLinkList = Annotated[list[SocialLink], Field(max_length=SOCIAL_LINKS_MAX)]
# `null` is accepted as "no links" and stored and returned as `[]`.
SocialLinks = Annotated[
    _SocialLinkList,
    BeforeValidator(_none_as_empty_list, json_schema_input_type=_SocialLinkList | None),
]


class ClientCreate(BaseModel):
    """Body of `POST /clients`. Unknown fields are ignored (Pydantic default)."""

    first_name: Name
    last_name: Name
    email: Email
    description: Description = ""
    social_links: SocialLinks = Field(default_factory=list)


class Client(ClientCreate):
    """A stored client, as returned by the API."""

    id: UUID
    created_at: datetime
