"""Matched file ingestion trials on a new loopback database. Run with make benchmark-imports."""

import asyncio
import io
import json
import random
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter
from xml.sax.saxutils import escape

import pypdfium2 as pdf
from psycopg import AsyncConnection

from search_api.clients.postgres import PostgresClientRepository
from search_api.clients.service import ClientService
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.db.pool import make_pool
from search_api.documents.chunker import chunk
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.documents.service import DocumentService
from search_api.domain.clients import ClientCreate
from search_api.embeddings.fastembed import MODEL, FastEmbedder
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.uploads.extract import extract
from search_api.uploads.jobs import Job, Worker
from search_api.uploads.postgres import PostgresUploads

SAMPLE = Path("docs/samples/harbour-statements.pdf")
MODELS = {"BGE Small": MODEL, "MiniLM": "sentence-transformers/all-MiniLM-L6-v2"}


def word_file(text: str) -> bytes:
    """A minimal WordprocessingML body without pagination hints or media."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p></w:body></w:document>",
        )
    return buf.getvalue()


def fixtures() -> dict[int, dict[str, bytes]]:
    cases = {}
    with pdf.PdfDocument(str(SAMPLE)) as source:
        for pages in (1, 21, 84):
            buf = io.BytesIO()
            with pdf.PdfDocument.new() as document:
                document.import_pages(source, pages=[i % len(source) for i in range(pages)])
                document.save(buf)
            raw = buf.getvalue()
            doc, _ = extract("bill.pdf", "bill", raw)
            cases[pages] = {"pdf": raw, "txt": doc.content.encode(), "docx": word_file(doc.content)}
    return cases


def median_rows(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row["model"], row["pages"], row["format"], row["path"]].append(row)
    result = []
    for _, group in sorted(groups.items()):
        stats = {
            k: round(median(r[k] for r in group), 2) for k in ("parse_ms", "ack_ms", "ready_ms")
        }
        result.append({**group[0], **stats, "runs": len(group)})
    return result


async def run(port: int) -> None:
    from fastembed import TextEmbedding

    url = f"postgresql://search:search@127.0.0.1:{port}/search_scale"
    async with await AsyncConnection.connect(url) as conn:
        if await (
            await conn.execute("SELECT 1 FROM pg_tables WHERE schemaname='public'")
        ).fetchone():
            raise RuntimeError("benchmark expects a new local database")
    await migrate(url, discover_migrations(MIGRATIONS_DIR))
    cases = await asyncio.to_thread(fixtures)
    trials = []
    rng = random.Random(72)
    async with make_pool(url) as pool:
        clients = ClientService(PostgresClientRepository(pool))
        docs = PostgresDocumentRepository(pool)
        store = PostgresUploads(pool)
        summary = ExtractiveSummarizer()
        owner = await clients.create(
            ClientCreate(first_name="Nora", last_name="Reed", email="nora@example.org")
        )
        cache = str(Path.home() / ".cache/fastembed")
        for model, name in MODELS.items():
            embedder = FastEmbedder(
                lambda n=name: TextEmbedding(model_name=n, cache_dir=cache, threads=2)
            )
            await embedder.passages(["Warm up the model."])
            service = DocumentService(docs, clients, embedder, summary, max_documents=500)
            worker = Worker(store, embedder, summary)
            for cycle in range(3):
                order = [
                    (p, fmt, path) for p in cases for fmt in cases[p] for path in ("sync", "queued")
                ]
                rng.shuffle(order)
                for pages, fmt, path in order:
                    raw = cases[pages][fmt]
                    start = perf_counter()
                    await service.check_capacity(str(owner.id))
                    before = perf_counter()
                    text, large = await asyncio.to_thread(extract, "bill." + fmt, "bill", raw)
                    parsed = perf_counter()
                    if path == "sync":
                        stored = await service.create(str(owner.id), text)
                        ack = ready = perf_counter()
                        key = stored.id
                    else:
                        job = Job.new(owner.id, text.title, text.content)
                        await store.enqueue(job)
                        ack = perf_counter()
                        await worker.run(job.id)
                        ready = perf_counter()
                        key = job.id
                    passages = len(chunk(text.title, text.content))
                    marker = "HARBOUR2001" if pages == 1 else "HARBOUR2021"
                    async with pool.connection() as conn:
                        rows = await conn.execute(
                            """SELECT count(*) FROM document_chunks c
                            JOIN documents d ON c.document_id=d.id WHERE d.id=%s
                            AND d.search_tsv @@ plainto_tsquery('public.search_english',%s)
                            AND d.content=%s""",
                            (key, marker, cases[pages]["txt"].decode()),
                        )
                        if await rows.fetchone() != (passages,):
                            raise RuntimeError("incomplete or inconsistent import")
                    await docs.delete(key)
                    trials.append(
                        {
                            "model": model,
                            "pages": pages,
                            "format": fmt,
                            "path": path,
                            "default": large == (path == "queued"),
                            "chunks": passages,
                            "parse_ms": (parsed - before) * 1000,
                            "ack_ms": (ack - start) * 1000,
                            "ready_ms": (ready - start) * 1000,
                        }
                    )
                print(model, "round", cycle + 1, "complete", file=sys.stderr)
    print(json.dumps(median_rows(trials), indent=2))


if __name__ == "__main__":
    asyncio.run(run(int(sys.argv[1])))
