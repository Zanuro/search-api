"""`make seed`: load the golden dataset through the public API and print fixture key → id.

Verify existing owners and their documents before resuming an interrupted import.
Run: `python -m search_api.seed [--api-url URL | --in-process MODEL_DIR] [--dataset PATH]`.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Annotated, Final, Self
from uuid import UUID

import httpx
from pydantic import BaseModel, Field, SecretStr, TypeAdapter, ValidationError, model_validator

from search_api.config import Settings, load_settings
from search_api.domain.clients import Client, ClientCreate
from search_api.domain.documents import Document, DocumentCreate
from search_api.domain.search import LIMIT_MAX, ClientHit
from search_api.factory import build_app

DEFAULT_API_URL: Final = "http://localhost:8000"
DEFAULT_DATASET: Final = Path("evals/datasets/search_golden.json")
TIMEOUT_S: Final = 40.0  # Allow a cold local Qwen load plus embedding and storage.
_CLIENT: Final = TypeAdapter(Client)
_CLIENT_HITS: Final = TypeAdapter(list[ClientHit])
_DOCUMENT: Final = TypeAdapter(Document)
_DOCUMENTS: Final = TypeAdapter(list[Document])


class SeedError(Exception):
    """The dataset is unusable or the API refused it; the message says which fixture."""


# Only fixture identifiers are safe to include in diagnostics.
FixtureKey = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.-]+$")]


class SeedClient(ClientCreate):
    key: FixtureKey


class SeedDocument(DocumentCreate):
    key: FixtureKey
    client: FixtureKey


class SeedDataset(BaseModel):
    """The `clients` and `documents` of the golden dataset (other sections are ignored)."""

    clients: list[SeedClient]
    documents: list[SeedDocument]

    @model_validator(mode="after")
    def _unambiguous_fixtures(self) -> Self:
        keys: set[str] = set()
        for fixture in [*self.clients, *self.documents]:
            if fixture.key in keys:
                raise ValueError(f"duplicate fixture key {fixture.key}")
            keys.add(fixture.key)
        emails: set[str] = set()
        for client in self.clients:
            if client.email.lower() in emails:
                raise ValueError(f"duplicate email for client {client.key}")
            emails.add(client.email.lower())
        clients = {c.key for c in self.clients}
        titles: set[tuple[str, str]] = set()
        contents: set[tuple[str, str]] = set()
        for document in self.documents:
            title = (document.client, document.title)
            content = (document.client, document.content)
            if title in titles or content in contents:
                raise ValueError(f"duplicate title or content for document {document.key}")
            titles.add(title)
            contents.add(content)
            if document.client not in clients:
                raise ValueError(
                    f"document {document.key} refers to unknown client {document.client}"
                )
        return self


class SeededItem(BaseModel):
    key: str
    has_llm_tags: bool = False
    id: UUID
    created: bool

    def render(self) -> str:
        suffix = "" if self.created else " (already present)"
        return f"  {self.key} → {self.id}{suffix}"


class SeedReport(BaseModel):
    clients: list[SeededItem] = Field(default_factory=list)
    documents: list[SeededItem] = Field(default_factory=list)

    @property
    def created_clients(self) -> int:
        return sum(item.created for item in self.clients)

    @property
    def created_documents(self) -> int:
        return sum(item.created for item in self.documents)

    def render(self) -> str:
        lines = ["clients", *(item.render() for item in self.clients)]
        lines.extend(["documents", *(item.render() for item in self.documents)])
        added = _counts(self.created_clients, self.created_documents)
        present = _counts(
            len(self.clients) - self.created_clients, len(self.documents) - self.created_documents
        )
        lines.append(f"{added} created. {present} already present.")
        return "\n".join(lines)


def _counts(clients: int, documents: int) -> str:
    client = "client" if clients == 1 else "clients"
    document = "document" if documents == 1 else "documents"
    return f"{clients} {client} and {documents} {document}"


def load_dataset(path: Path) -> SeedDataset:
    try:
        return SeedDataset.model_validate_json(path.read_bytes())
    except FileNotFoundError as exc:
        raise SeedError(f"dataset not found: {path}") from exc
    except OSError as exc:
        raise SeedError(f"cannot read dataset {path}: {exc.strerror}") from exc
    except ValidationError as exc:
        reasons = "; ".join(error["msg"] for error in exc.errors())
        raise SeedError(f"invalid dataset {path}: {reasons}") from exc


def api_headers(api_keys: tuple[SecretStr, ...], api_url: str | None = None) -> dict[str, str]:
    """Use one key in process or locally. Keep credentials off arbitrary --api-url targets."""
    if api_url is not None and api_url != "http://api:8000":
        try:
            host = httpx.URL(api_url).host
        except httpx.InvalidURL as exc:
            raise SeedError("invalid --api-url") from exc
        if host not in {"localhost", "127.0.0.1", "::1"}:
            return {}
    return {"X-API-Key": api_keys[0].get_secret_value()} if api_keys else {}


async def seed(
    api: httpx.AsyncClient, dataset: SeedDataset, *, require_fresh: bool = False
) -> SeedReport:
    """Verify each owner before repair. Evaluation requires every client to be new."""
    report = SeedReport()
    for client in dataset.clients:
        owner = await _seed_client(api, client, require_fresh)
        report.clients.append(owner)
        fixtures = [d for d in dataset.documents if d.client == client.key]
        report.documents.extend(await _seed_documents(api, owner, fixtures))
    return report


async def _seed_client(
    api: httpx.AsyncClient, client: SeedClient, require_fresh: bool
) -> SeededItem:
    label = f"client {client.key}"
    response = await _post(api, "/clients", client, label)
    if response.status_code == 409:
        if require_fresh:
            raise SeedError("database not empty: run the eval against a fresh database (make eval)")
        candidate = await _lookup_owner(api, client)
    else:
        candidate = _decode(response, label, _CLIENT)
    owner_id = _verified_client_id(client, candidate)
    stored = await _read(api, f"/clients/{owner_id}", label, _CLIENT)
    if stored != candidate or stored.model_fields_set != candidate.model_fields_set:
        raise _conflict(label)
    return SeededItem(key=client.key, id=owner_id, created=response.status_code == 201)


async def _seed_documents(
    api: httpx.AsyncClient, owner: SeededItem, fixtures: list[SeedDocument]
) -> list[SeededItem]:
    path = f"/clients/{owner.id}/documents"
    # Check every title and body for this owner before filling even the first gap.
    existing = {} if owner.created else await _inventory(api, path, owner, fixtures)
    expected = existing.copy()
    for fixture in fixtures:
        if fixture.key not in existing:
            expected[fixture.key] = await _create_document(api, path, owner.id, fixture)

    stored = (
        existing if len(existing) == len(fixtures) else await _inventory(api, path, owner, fixtures)
    )
    items = []
    for fixture in fixtures:
        key = fixture.key
        document = expected[key]
        if stored.get(key) != document:
            raise _conflict(f"document {key}")
        items.append(
            SeededItem(
                key=key,
                id=document.id,
                created=key not in existing,
                has_llm_tags=document.summary_source == "llm" and bool(document.tags),
            )
        )
    return items


async def _create_document(
    api: httpx.AsyncClient, path: str, owner_id: UUID, fixture: SeedDocument
) -> Document:
    label = f"document {fixture.key}"
    response = await _post(api, path, fixture, label)
    if response.status_code == 409:
        raise _conflict(label)
    row = _decode(response, label, _DOCUMENT)
    if row.client_id != owner_id or not _match_document(fixture, [row]):
        raise _conflict(label)
    return row


async def _inventory(
    api: httpx.AsyncClient, path: str, owner: SeededItem, fixtures: list[SeedDocument]
) -> dict[str, Document]:
    label = f"client {owner.key}"
    found: dict[str, Document] = {}
    params = None
    previous = None
    while True:
        response = await _get(api, path, label, params)
        rows = _decode(response, label, _DOCUMENTS)
        for row in rows:
            key = row.created_at, row.id
            if (
                row.client_id != owner.id
                or row.created_at.tzinfo is None
                or (previous and key >= previous)
            ):
                raise _conflict(label)
            previous = key
        for fixture in fixtures:
            if doc := _match_document(fixture, rows):
                if fixture.key in found:
                    raise _conflict(f"document {fixture.key}")
                found[fixture.key] = doc
        token = response.headers.get("X-Next-Cursor")
        if token is None:
            return found
        if not rows or not token or len(token) > 512 or params == {"cursor": token}:
            raise _conflict(label)
        params = {"cursor": token}


def _match_document(fixture: SeedDocument, stored: list[Document]) -> Document | None:
    matches = [d for d in stored if d.title == fixture.title or d.content == fixture.content]
    if not matches:
        return None
    if (
        len(matches) != 1
        or matches[0].title != fixture.title
        or matches[0].content != fixture.content
    ):
        raise _conflict(f"document {fixture.key}")
    return matches[0]


async def _read[T](
    api: httpx.AsyncClient,
    path: str,
    label: str,
    adapter: TypeAdapter[T],
    *,
    params: dict[str, str] | None = None,
) -> T:
    return _decode(await _get(api, path, label, params), label, adapter)


async def _get(
    api: httpx.AsyncClient, path: str, label: str, params: dict[str, str] | None
) -> httpx.Response:
    try:
        response = await api.get(path, params=params, follow_redirects=False)
    except httpx.RequestError as exc:
        raise SeedError(f"{label}: cannot reach the API") from exc
    if response.status_code != 200:
        raise SeedError(f"{label}: {response.status_code} during verification")
    return response


def _decode[T](response: httpx.Response, label: str, adapter: TypeAdapter[T]) -> T:
    try:
        return adapter.validate_json(response.content)
    except ValidationError as exc:
        raise SeedError(f"{label}: unexpected response body") from exc


async def _lookup_owner(api: httpx.AsyncClient, client: SeedClient) -> Client:
    hits = await _read(
        api,
        "/search",
        f"client {client.key}",
        _CLIENT_HITS,
        params={"q": client.email, "type": "client", "limit": str(LIMIT_MAX)},
    )
    matches = [hit.client for hit in hits if hit.client.email.lower() == client.email.lower()]
    if len(matches) != 1:
        raise _conflict(f"client {client.key}")
    return matches[0]


def _verified_client_id(fixture: SeedClient, stored: Client) -> UUID:
    fields = stored.model_dump(include=set(ClientCreate.model_fields), exclude_unset=True)
    if fields != fixture.model_dump(exclude={"key"}):
        raise _conflict(f"client {fixture.key}")
    return stored.id


def _conflict(label: str) -> SeedError:
    return SeedError(
        f"{label}: cannot verify a unique fixture. "
        "Please inspect the stored records and resolve differences before retrying."
    )


async def _post(
    api: httpx.AsyncClient, path: str, fixture: SeedClient | SeedDocument, label: str
) -> httpx.Response:
    body = fixture.model_dump(mode="json", exclude={"key", "client"})
    try:
        response = await api.post(path, json=body, follow_redirects=False)
    except httpx.RequestError as exc:
        raise SeedError(f"{label}: cannot reach the API") from exc
    if response.status_code not in (201, 409):
        reason = httpx.codes.get_reason_phrase(response.status_code).capitalize()
        raise SeedError(f"{label}: {response.status_code} {reason}")
    return response


async def seed_in_process(
    settings: Settings, dataset: SeedDataset, model_dir: Path | None = None
) -> SeedReport:
    """Use the deployed model and the direct database URL without sending a key over HTTP."""
    app = build_app(settings, model_dir=model_dir)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://seed",
            headers=api_headers(settings.api_keys),
        ) as api,
    ):
        return await seed(api, dataset)


async def _run(api_url: str, dataset: SeedDataset, keys: tuple[SecretStr, ...]) -> SeedReport:
    headers = api_headers(keys, api_url)
    async with httpx.AsyncClient(base_url=api_url, timeout=TIMEOUT_S, headers=headers) as api:
        return await seed(api, dataset)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--api-url", default=DEFAULT_API_URL)
    target.add_argument("--in-process", type=Path, metavar="MODEL_DIR")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args(argv)
    try:
        dataset = load_dataset(args.dataset)  # sync file read, outside the event loop
        settings = load_settings()
        if args.in_process:
            report = asyncio.run(seed_in_process(settings, dataset, args.in_process))
        else:
            report = asyncio.run(_run(args.api_url, dataset, settings.api_keys))
    except SeedError as exc:
        print(f"seed failed: {exc}", file=sys.stderr)
        return 1
    print(report.render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
