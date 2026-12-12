"""Disposable release scenarios. Run with bash scripts/rehearse.sh."""

import asyncio
import os
from dataclasses import dataclass
from typing import NamedTuple

import httpx
import psycopg
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations
from search_api.seed import (
    DEFAULT_DATASET,
    SeedClient,
    SeedDataset,
    SeedDocument,
    SeedError,
    SeedReport,
    load_dataset,
    seed_in_process,
)
from tests.live import checks

pytestmark = pytest.mark.integration
DB = "postgresql://search:search@db:5432/search"


class Keys(NamedTuple):
    retired: SecretStr
    misconfigured: SecretStr
    current: SecretStr


def access(revision: str, keys: Keys) -> tuple[int, ...]:
    with httpx.Client(base_url=f"http://{revision}:8000", trust_env=False) as api:
        return tuple(
            api.get(
                "/search",
                params={"q": "sample", "type": "client"},
                headers={"X-API-Key": key.get_secret_value()},
                follow_redirects=False,
            ).status_code
            for key in keys
        )


@dataclass
class Alias:
    active: str = "r1"
    previous: str | None = None

    def release(self, settings: Settings, data: SeedDataset, target: str) -> SeedReport:
        report = asyncio.run(seed_in_process(settings, data))
        self._route(target)
        return report

    def _route(self, target: str) -> None:
        self.previous, self.active = self.active, target

    def recover(
        self, target: str, keys: Keys, db: psycopg.Connection, supported: tuple[str, ...]
    ) -> None:
        if schema(db) != supported:
            raise ValueError("incompatible schema")
        if access(target, keys) != (401, 401, 200):
            raise ValueError("unsafe key generation")
        self._route(target)

    def client(self) -> httpx.Client:
        return httpx.Client(base_url=f"http://{self.active}:8000", trust_env=False)


def schema(db: psycopg.Connection) -> tuple[str, ...]:
    rows = db.execute("SELECT version FROM schema_migrations ORDER BY version")
    versions = tuple(row[0] for row in rows)
    assert versions == tuple(m.version for m in discover_migrations(MIGRATIONS_DIR))
    return versions


def snapshot(db: psycopg.Connection, clients: int, documents: int) -> set[str]:
    assert db.execute("SELECT count(*) FROM clients").fetchone() == (clients,)
    assert db.execute("SELECT count(*) FROM documents").fetchone() == (documents,)
    # Each short document in this drill has one vector.
    assert db.execute("SELECT count(*) FROM document_chunks").fetchone() == (documents,)
    rows = db.execute("""
        SELECT md5(c::text) FROM clients c
        UNION ALL SELECT md5(d::text) FROM documents d
        UNION ALL SELECT md5(v::text) FROM document_chunks v
    """)
    return {row[0] for row in rows}


def interrupt(
    alias: Alias, settings: Settings, db: psycopg.Connection, data: SeedDataset
) -> set[str]:
    second = data.clients[1]
    outsider = SeedClient(
        key="outside", first_name="Another", last_name="Client", email="outside@example.org"
    )
    note = SeedDocument(key="note", client=outsider.key, title="Meeting", content="Call on Monday.")
    initial = SeedDataset(clients=[second, outsider], documents=[note])
    asyncio.run(seed_in_process(settings, initial))
    before = snapshot(db, 2, 1)
    changed = data.model_copy(deep=True)
    changed.clients[1].first_name = "Changed"
    with pytest.raises(SeedError, match=f"client {second.key}: cannot verify"):
        alias.release(settings, changed, "r2")
    assert alias.active == "r1" and alias.previous is None
    versions = schema(db)
    partial = snapshot(db, 3, 4)
    assert before < partial
    print(f"Seed conflict, active=r1 migration={versions[-1]} fixture clients=2 documents=3")
    return partial


def resume(alias: Alias, settings: Settings, db: psycopg.Connection, data: SeedDataset) -> set[str]:
    partial = interrupt(alias, settings, db, data)
    report = alias.release(settings, data, "r2")
    assert (report.created_clients, report.created_documents) == (6, 15)
    complete = snapshot(db, 9, 19)
    assert partial < complete
    repeat = asyncio.run(seed_in_process(settings, data))
    assert (repeat.created_clients, repeat.created_documents) == (0, 0)
    assert (len(repeat.clients), len(repeat.documents)) == (8, 18)
    assert complete == snapshot(db, 9, 19)
    print("Retry created 6/15, repeat created 0/0, verified 8/18")
    return complete


def fix_forward(alias: Alias, keys: Keys, db: psycopg.Connection) -> None:
    versions = schema(db)
    assert (alias.active, alias.previous) == ("r2", "r1")
    with (
        alias.client() as api,
        pytest.raises(pytest.fail.Exception, match="semantic first - HTTP 401"),
    ):
        checks.semantic(api, keys.current)
    print(f"Smoke 401 active={alias.active} previous={alias.previous} schema={versions[-1]}")
    assert access("r1", keys) == (200, 401, 401)
    assert access("r2", keys) == (401, 200, 401)
    print("r1=retired r2=misconfigured")
    with pytest.raises(ValueError, match="key generation"):
        alias.recover("r1", keys, db, versions)
    assert alias.active == "r2"
    with pytest.raises(ValueError, match="schema"):
        alias.recover("r3", keys, db, versions[:-1])
    assert alias.active == "r2"
    print("Rejected retired key and incompatible schema, active=r2")
    alias.recover("r3", keys, db, versions)
    assert (alias.active, alias.previous) == ("r3", "r2")
    assert access(alias.active, keys) == (401, 401, 200)


def verify(alias: Alias, keys: Keys) -> None:
    with alias.client() as api:
        first, repeat_time = checks.semantic(api, keys.current)
        print(f"Recovered active=r3 first={first:.3f}s repeat={repeat_time:.3f}s")
        checks.health(api)
        checks.swagger(api)
        checks.challenge(api, invalid=False)
        checks.challenge(api, invalid=True)
        checks.client(api, keys.current)
        checks.address(api, keys.current)
        checks.unrelated(api, keys.current)


def test_release_recovery() -> None:
    alias = Alias()
    keys = Keys(
        SecretStr(os.environ["OLD_KEY_GENERATION"]),
        SecretStr(os.environ["BAD_KEY_GENERATION"]),
        SecretStr(os.environ["NEW_KEY_GENERATION"]),
    )
    settings = Settings(database_url=SecretStr(DB), api_keys=(keys.current,))
    with psycopg.connect(DB, autocommit=True) as db:
        versions = schema(db)
        complete = resume(alias, settings, db, load_dataset(DEFAULT_DATASET))
        fix_forward(alias, keys, db)
        verify(alias, keys)
        assert schema(db) == versions
        assert snapshot(db, 9, 19) == complete
    print("Eight checks passed, old=401 wrong=401 current=200. Unrelated rows unchanged.")
