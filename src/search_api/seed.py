"""`make seed`: load the golden dataset through the public API and print fixture key → id.

Idempotent by email: a client the API already has (`409`) is skipped together with its documents,
so a second run creates nothing.
Run: `python -m search_api.seed [--api-url URL | --in-process MODEL_DIR] [--dataset PATH]`.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Final, Self
from uuid import UUID

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError, model_validator

from search_api.config import Settings, load_settings
from search_api.domain.clients import ClientCreate
from search_api.domain.documents import DocumentCreate
from search_api.factory import build_app
from search_api.summaries import SummarySource, Tags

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
    has_llm_tags: bool = False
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
    summary_source: SummarySource | None = None
    tags: Tags = Field(default_factory=list)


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


async def seed(api: httpx.AsyncClient, dataset: SeedDataset) -> SeedReport:
    report = SeedReport()
    for client in dataset.clients:
        owner = await _create(api, "/clients", client, "client")
        report.clients.append(owner)
        if owner.id is None:
            continue
        for document in (d for d in dataset.documents if d.client == client.key):
            path = f"/clients/{owner.id}/documents"
            report.documents.append(await _create(api, path, document, "document"))
    return report


async def _create(
    api: httpx.AsyncClient, path: str, fixture: SeedClient | SeedDocument, kind: str
) -> SeededItem:
    """POST one fixture. Keep only its id and tag coverage, never the generated text."""
    label = f"{kind} {fixture.key}"
    body = fixture.model_dump(mode="json", exclude={"key", "client"})
    try:
        response = await api.post(path, json=body)
    except httpx.TransportError as exc:
        raise SeedError(f"cannot reach the API at {api.base_url}: {exc}") from exc
    if response.status_code == httpx.codes.CONFLICT:
        return SeededItem(key=fixture.key, id=None)
    if response.status_code != httpx.codes.CREATED:
        raise SeedError(f"{label}: {response.status_code} {_title(response)}")
    try:
        created = _Created.model_validate_json(response.content)
        return SeededItem(
            key=fixture.key,
            id=created.id,
            has_llm_tags=created.summary_source == "llm" and bool(created.tags),
        )
    except ValidationError as exc:
        raise SeedError(f"{label}: unexpected response body") from exc


def _title(response: httpx.Response) -> str:
    try:
        return _ProblemTitle.model_validate_json(response.content).title
    except ValidationError:
        return response.reason_phrase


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
