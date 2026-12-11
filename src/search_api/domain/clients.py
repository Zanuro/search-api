"""Client request/response models."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ClientCreate(BaseModel):
    """Body of `POST /clients`. Unknown fields are ignored (Pydantic default)."""

    first_name: str
    last_name: str
    email: str
    description: str | None = None
    social_links: list[str] = Field(default_factory=list)


class Client(ClientCreate):
    """A stored client, as returned by the API."""

    id: UUID
    created_at: datetime
