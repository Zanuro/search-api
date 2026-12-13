from uuid import uuid4

import pytest
from psycopg import AsyncConnection

from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.embeddings.fake import FakeEmbedder
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.uploads.jobs import Job, Worker
from search_api.uploads.postgres import PostgresUploads


@pytest.fixture
async def uploads(empty_database):
    await migrate(empty_database, discover_migrations(MIGRATIONS_DIR))
    owner = uuid4()
    async with (
        make_pool(empty_database) as pool,
        await AsyncConnection.connect(empty_database, autocommit=True) as db,
    ):
        await db.execute(
            "INSERT INTO clients(id,first_name,last_name,email,created_at) "
            "VALUES (%s,'Test','Client','test@example.org',now())",
            (owner,),
        )
        yield PostgresUploads(pool), PostgresDocumentRepository(pool), db, owner


async def test_worker_resumes_after_lease_and_commits_only_complete_documents(uploads):
    store, docs, db, owner = uploads
    job = Job.new(owner, "Tax letter", "tax " * 6400)
    await store.enqueue(job)
    first = await store.claim(job.id)
    assert first and not await store.claim(job.id)
    assert await store.append(first, [("first", [1.0] + [0.0] * 383)])
    assert await docs.get(job.id) is None
    assert (await store.status(job.id)).completed == 1
    await db.execute("UPDATE import_jobs SET lease_until=now()-interval '1 minute'")
    await Worker(store, FakeEmbedder(), ExtractiveSummarizer()).run(job.id)
    assert (await docs.get(job.id)).title == "Tax letter"
    assert await store.status(job.id) is None
    assert not await store.append(first, [("stale", [1.0] + [0.0] * 383)])
    assert (await (await db.execute("SELECT count(*) FROM document_chunks")).fetchone())[
        0
    ] == job.total
    assert (await (await db.execute("SELECT count(*) FROM import_chunks")).fetchone())[0] == 0


async def test_client_deletion_cancels_pending_work_and_clears_staging(uploads):
    store, _docs, db, owner = uploads
    job = Job.new(owner, "Letter", "text")
    await store.enqueue(job)
    await store.part(owner, None, 1, 2, "a.pdf", b"data")
    await db.execute("DELETE FROM clients")
    assert await store.claim(job.id) is None
    assert (await (await db.execute("SELECT count(*) FROM import_parts")).fetchone())[0] == 0


async def test_recovery_expires_abandoned_bytes_and_picks_up_work_after_restart(uploads):
    store, docs, db, owner = uploads
    job = Job.new(owner, "Letter", "tax")
    await store.enqueue(job)
    assert await docs.count() == 1
    await store.part(owner, None, 1, 2, "a.pdf", b"data")
    await db.execute("UPDATE import_parts SET created_at=now()-interval '31 minutes'")
    worker = Worker(store, FakeEmbedder(), ExtractiveSummarizer())
    await worker.recover_one()
    assert await docs.get(job.id)
    assert (await (await db.execute("SELECT count(*) FROM import_parts")).fetchone())[0] == 0
