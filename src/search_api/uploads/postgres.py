"""Short transactions for staging, checkpoints and atomic publication."""

from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.documents.postgres import _INSERT
from search_api.documents.repository import Chunks
from search_api.domain.documents import Document
from search_api.domain.errors import ClientNotFound
from search_api.uploads.extract import UploadError
from search_api.uploads.jobs import MAX_FAILURES, Job, Progress, conflict

_EXPIRY = """DELETE FROM import_parts WHERE id IN
    (SELECT id FROM import_parts WHERE created_at<now()-interval '30 minutes')"""


class PostgresUploads:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self.pool = pool

    async def part(
        self, owner: UUID, key: UUID | None, index: int, count: int, name: str, data: bytes
    ) -> UUID | bytes:
        try:
            async with pooled_connection(self.pool) as db:
                # A workspace-wide cap keeps abandoned binaries from filling the demo database.
                await db.execute("SELECT pg_advisory_xact_lock(71001)")
                await db.execute(_EXPIRY)
                if key is None:
                    rows = await db.execute("SELECT count(*) FROM import_parts WHERE part=1")
                    if (await rows.fetchall())[0][0] >= 3:
                        raise UploadError(409, "Three transfers are in progress. Try again later.")
                    key = uuid4()
                else:
                    rows = await db.execute(
                        """SELECT count(*) FROM import_parts
                       WHERE id=%s AND client_id=%s AND name=%s AND parts=%s""",
                        (key, owner, name, count),
                    )
                    if (await rows.fetchall())[0][0] != index - 1:
                        raise conflict()
                if index == count:
                    rows = await db.execute(
                        "DELETE FROM import_parts WHERE id=%s RETURNING part,data", (key,)
                    )
                    return b"".join(row[1] for row in sorted(await rows.fetchall())) + data
                await db.execute(
                    """INSERT INTO import_parts(id,client_id,name,part,parts,data)
                    VALUES (%s,%s,%s,%s,%s,%s)""",
                    (key, owner, name, index, count, data),
                )
                return key
        except psycopg.errors.ForeignKeyViolation as exc:
            raise ClientNotFound from exc

    async def enqueue(self, job: Job) -> None:
        try:
            async with pooled_connection(self.pool) as db:
                await db.execute(
                    """INSERT INTO import_jobs(id,client_id,title,content,total,pdf_page_starts)
                    VALUES (%(id)s,%(client_id)s,%(title)s,%(content)s,%(total)s,
                            %(pdf_page_starts)s)""",
                    job.model_dump(),
                )
        except psycopg.errors.ForeignKeyViolation as exc:
            raise ClientNotFound from exc

    async def claim(self, key: UUID) -> Job | None:
        async with pooled_connection(self.pool) as db:
            cursor = db.cursor(row_factory=dict_row)
            await cursor.execute(
                """UPDATE import_jobs SET lease=%s, lease_until=now()+interval '75 seconds'
                WHERE id=%s AND failures<%s AND (lease IS NULL OR lease_until<now())
                RETURNING *""",
                (uuid4(), key, MAX_FAILURES),
            )
            row = await cursor.fetchone()
        return Job.model_validate(row) if row else None

    async def status(self, key: UUID) -> Progress | None:
        async with pooled_connection(self.pool) as db:
            rows = await db.execute(
                """SELECT completed,total,failures,lease_until>now()
                FROM import_jobs WHERE id=%s""",
                (key,),
            )
            row = await rows.fetchone()
        if row is None:
            return None
        progress = Progress(
            id=key, status="processing" if row[3] else "pending", completed=row[0], total=row[1]
        )
        if row[2] >= MAX_FAILURES:
            progress.status = "failed"
        return progress

    async def append(self, job: Job, batch: Chunks) -> bool:
        async with pooled_connection(self.pool) as db:
            updated = await db.execute(
                """UPDATE import_jobs
                SET completed=completed+%s,lease_until=now()+interval '75 seconds'
                WHERE id=%s AND lease=%s AND completed=%s""",
                (len(batch), job.id, job.lease, job.completed),
            )
            if not updated.rowcount:
                return False
            async with db.cursor() as cursor:
                await cursor.executemany(
                    """INSERT INTO import_chunks(job_id,ordinal,text,embedding)
                    VALUES (%s,%s,%s,%s::vector)""",
                    [
                        (job.id, i, text, str(vector))
                        for i, (text, vector) in enumerate(batch, job.completed)
                    ],
                )
        return True

    async def finish(self, job: Job, doc: Document) -> None:
        async with pooled_connection(self.pool) as db:
            lock = await db.execute(
                """SELECT id FROM import_jobs
                WHERE id=%s AND lease=%s AND completed=total FOR UPDATE""",
                (job.id, job.lease),
            )
            if await lock.fetchone() is None:
                return
            await db.execute(_INSERT, {**doc.model_dump(), "pdf_page_starts": doc.pdf_page_starts})
            await db.execute(
                """INSERT INTO document_chunks(document_id,ordinal,text,embedding)
                SELECT job_id,ordinal,text,embedding FROM import_chunks WHERE job_id=%s""",
                (job.id,),
            )
            await db.execute("DELETE FROM import_jobs WHERE id=%s", (job.id,))

    async def release(self, job: Job, failed: bool) -> None:
        async with pooled_connection(self.pool) as db:
            await db.execute(
                """UPDATE import_jobs SET lease=NULL,lease_until=NULL,failures=failures+%s
                WHERE id=%s AND lease=%s""",
                (int(failed), job.id, job.lease),
            )

    async def recover(self) -> UUID | None:
        async with pooled_connection(self.pool) as db:
            await db.execute("SELECT pg_advisory_xact_lock(71001)")
            await db.execute(_EXPIRY)
            await db.execute(
                """DELETE FROM import_jobs WHERE failures>=%s AND
                created_at<now()-interval '1 day'""",
                (MAX_FAILURES,),
            )
            rows = await db.execute(
                """SELECT id FROM import_jobs WHERE failures<%s
                AND (lease IS NULL OR lease_until<now()) ORDER BY created_at LIMIT 1""",
                (MAX_FAILURES,),
            )
            row = await rows.fetchone()
        return row[0] if row else None
