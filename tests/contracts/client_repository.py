"""Behaviour every ClientRepository adapter must share.

Subclass in each lane and provide a `repository` fixture: the in-memory adapter in `tests/unit`,
the Postgres adapter in `tests/db`. Keeps the Fake and the SQL from drifting apart (D-015).
"""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from search_api.clients.repository import ClientRepository
from search_api.domain.clients import Client
from search_api.domain.errors import DuplicateEmail


def make_client(**overrides: object) -> Client:
    fields: dict[str, object] = {
        "id": uuid4(),
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@neviswealth.com",
        "description": "Founder of NevisWealth",
        "social_links": ["https://linkedin.com/in/johndoe"],
        "created_at": datetime(2026, 12, 11, 9, 30, 15, 123456, tzinfo=UTC),
    }
    return Client.model_validate(fields | overrides)


class ClientRepositoryContract:
    async def test_added_client_reads_back_with_every_field(self, repository: ClientRepository):
        client = make_client()

        await repository.add(client)

        assert await repository.get(client.id) == client

    async def test_optional_fields_round_trip_empty(self, repository: ClientRepository):
        client = make_client(description=None, social_links=[])

        await repository.add(client)

        assert await repository.get(client.id) == client

    async def test_unknown_id_reads_as_none(self, repository: ClientRepository):
        await repository.add(make_client())

        assert await repository.get(uuid4()) is None

    async def test_same_email_in_any_letter_case_is_a_duplicate(self, repository: ClientRepository):
        first = make_client(email="john.doe@neviswealth.com")
        await repository.add(first)

        with pytest.raises(DuplicateEmail):
            await repository.add(make_client(email="JOHN.DOE@NevisWealth.com"))

        assert await repository.get(first.id) == first

    async def test_different_emails_are_not_duplicates(self, repository: ClientRepository):
        await repository.add(make_client(email="john.doe@neviswealth.com"))
        jane = make_client(email="jane.doe@neviswealth.com")

        await repository.add(jane)

        assert await repository.get(jane.id) == jane
