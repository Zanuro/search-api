"""`make seed`: load the golden dataset through the public API and print fixture key → id.

Idempotent by email: a client the API already has (`409`) is skipped together with its documents,
so a second run creates nothing. Run: `python -m search_api.seed [--api-url URL] [--dataset PATH]`.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Final, Self
from uuid import UUID

import httpx
from pydantic import BaseModel, Field, ValidationError, model_validator

from search_api.domain.clients import ClientCreate
from search_api.domain.documents import DocumentCreate

DEFAULT_API_URL: Final = "http://localhost:8000"
DEFAULT_DATASET: Final = Path("evals/datasets/search_golden.json")
TIMEOUT_S: Final = 10.0


class SeedError(Exception):
    """The dataset is unusable or the API refused it; the message says which fixture."""


class SeedClient(ClientCreate):
    key: str


class SeedDocument(DocumentCreate):
    key: str
    client: str


class SeedDataset(BaseModel):
    """The `clients` and `documents` of the golden dataset (other sections are ignored)."""

    clients: list[SeedClient]
    documents: list[SeedDocument]

    @model_validator(mode="after")
    def _documents_name_known_clients(self) -> Self:
        keys = {client.key for client in self.clients}
        for document in self.documents:
            if document.client not in keys:
                raise ValueError(
                    f"document {document.key} refers to unknown client {document.client}"
                )
        return self


class SeededItem(BaseModel):
    key: str
    id: UUID | None  # None: the client already existed and was skipped


class SeedReport(BaseModel):
    clients: list[SeededItem] = Field(default_factory=list)
    documents: list[SeededItem] = Field(default_factory=list)

    @property
    def created_clients(self) -> int:
        return sum(item.id is not None for item in self.clients)

    @property
    def created_documents(self) -> int:
        return len(self.documents)

    def render(self) -> str:
        lines = ["clients"]
        lines += [f"  {item.key} → {item.id or _SKIPPED}" for item in self.clients]
        lines.append("documents")
        lines += [f"  {item.key} → {item.id}" for item in self.documents]
        skipped = len(self.clients) - self.created_clients
        lines.append(
            f"{self.created_clients} clients and {self.created_documents} documents created; "
            f"{skipped} existing clients skipped."
        )
        return "\n".join(lines)


_SKIPPED: Final = "already exists, skipped with its documents"


class _Created(BaseModel):
    id: UUID


class _ProblemTitle(BaseModel):
    title: str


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


async def seed(api: httpx.AsyncClient, dataset: SeedDataset) -> SeedReport:
    report = SeedReport()
    for client in dataset.clients:
        client_id = await _create(api, "/clients", client, label=f"client {client.key}")
        report.clients.append(SeededItem(key=client.key, id=client_id))
        if client_id is None:
            continue
        for document in (d for d in dataset.documents if d.client == client.key):
            path = f"/clients/{client_id}/documents"
            document_id = await _create(api, path, document, label=f"document {document.key}")
            report.documents.append(SeededItem(key=document.key, id=document_id))
    return report


async def _create(api: httpx.AsyncClient, path: str, fixture: BaseModel, label: str) -> UUID | None:
    """POST one fixture: its new id, or None when the API says it exists (`409`)."""
    body = fixture.model_dump(mode="json", exclude={"key", "client"})
    try:
        response = await api.post(path, json=body)
    except httpx.TransportError as exc:
        raise SeedError(f"cannot reach the API at {api.base_url}: {exc}") from exc
    if response.status_code == httpx.codes.CONFLICT:
        return None
    if response.status_code != httpx.codes.CREATED:
        raise SeedError(f"{label}: {response.status_code} {_title(response)}")
    try:
        return _Created.model_validate_json(response.content).id
    except ValidationError as exc:
        raise SeedError(f"{label}: unexpected response body") from exc


def _title(response: httpx.Response) -> str:
    try:
        return _ProblemTitle.model_validate_json(response.content).title
    except ValidationError:
        return response.reason_phrase


async def _run(api_url: str, dataset: SeedDataset) -> SeedReport:
    async with httpx.AsyncClient(base_url=api_url, timeout=TIMEOUT_S) as api:
        return await seed(api, dataset)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args(argv)
    try:
        dataset = load_dataset(args.dataset)  # sync file read, outside the event loop
        report = asyncio.run(_run(args.api_url, dataset))
    except SeedError as exc:
        print(f"seed failed: {exc}", file=sys.stderr)
        return 1
    print(report.render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
