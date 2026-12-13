"""Warm search through FastAPI and real PostgreSQL. Run on a disposable DB via make benchmark."""

import asyncio
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

import httpx
from psycopg import AsyncConnection
from pydantic import SecretStr, TypeAdapter

from search_api.config import Settings
from search_api.db.migrations import MIGRATIONS_DIR, discover_migrations, migrate
from search_api.documents.chunker import chunk
from search_api.domain.search import SearchHit
from search_api.embeddings import Embedder
from search_api.factory import build_app, make_embedder
from search_api.seed import DEFAULT_DATASET, load_dataset, seed

CASES = (
    "NevisWealth",
    "address proof",
    "2023 tax filing",
    "Maria Garcia proof of address",
    "employee shares vesting",
    "quantum chromodynamics",
)
HITS = TypeAdapter(list[SearchHit])
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def correct(query: str, hits: list[SearchHit]) -> bool:
    docs = [hit.document for hit in hits if hit.type == "document"]
    if query == "NevisWealth":
        return bool(
            hits and hits[0].type == "client" and hits[0].client.email == "john.doe@neviswealth.com"
        )
    if query == "quantum chromodynamics":
        return not hits
    if query == "Maria Garcia proof of address":
        return (
            len(docs) == 2
            and all(d.owner_name == "María García" for d in docs)
            and {d.title for d in docs} == {"Bank statement June 2024", "Water and gas invoice"}
        )
    if query == "2023 tax filing":
        return len(docs) == 1 and docs[0].title == "2023 tax return"
    if query == "ledger":
        return len(docs) == 10 and all("Ledger" in d.title for d in docs)
    target = {
        "address proof": "Electricity bill March 2024",
        "employee shares vesting": "RSU grant letter",
    }[query]
    return any(hit.type == "document" and hit.document.title == target for hit in hits[:3])


def latency(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    return {
        f"p{p}_ms": round(ordered[math.ceil(p * len(ordered) / 100) - 1], 2) for p in (50, 95, 99)
    }


async def measure(
    api: httpx.AsyncClient, queries: list[str], concurrency: int
) -> dict[str, object]:
    """Closed loop. Each worker starts the next request when its previous one finishes."""
    pending = iter(queries)
    times: dict[str, list[float]] = defaultdict(list)
    attempts: list[float] = []
    errors: Counter[str] = Counter()
    failures: Counter[str] = Counter()

    async def worker() -> None:
        for q in pending:
            start = perf_counter()
            try:
                response = await api.get("/search", params={"q": q, "limit": 10})
            except httpx.TransportError:
                failures[q] += 1
                errors["transport"] += 1
                continue
            finally:
                elapsed = (perf_counter() - start) * 1000
                attempts.append(elapsed)
            if response.status_code != 200:
                errors[str(response.status_code)] += 1
            elif response.headers.get("X-Search-Degraded"):
                errors["degraded"] += 1
            else:
                try:
                    valid = correct(q, HITS.validate_json(response.content))
                except ValueError:
                    failures[q] += 1
                    errors["schema"] += 1
                    continue
                if valid:
                    times[q].append(elapsed)
                    continue
                errors["wrong hits"] += 1
            failures[q] += 1

    start = perf_counter()
    await asyncio.gather(*(worker() for _ in range(concurrency)))
    duration = perf_counter() - start
    successes = [t for group in times.values() for t in group]
    return {
        "concurrency": concurrency,
        "samples": len(queries),
        "ok": len(successes),
        "errors": dict(errors),
        "failures_by_query": dict(failures),
        "ok_per_second": round(len(successes) / duration, 2),
        "all_requests_ms": latency(attempts) if attempts else {},
        "latency": latency(successes) if successes else {},
        "by_query": {q: latency(samples) for q, samples in times.items()},
    }


async def verify_pages(api: httpx.AsyncClient) -> None:
    """Compare two ten-hit pages to a single twenty-hit request on unchanged data."""

    async def page(limit: int, cursor: str | None = None) -> tuple[list[UUID], str | None]:
        params = {"q": "ledger", "limit": str(limit)}
        if cursor:
            params["cursor"] = cursor
        response = await api.get("/search", params=params)
        if response.status_code != 200 or response.headers.get("X-Search-Degraded"):
            raise RuntimeError("pagination probe failed or degraded")
        hits = HITS.validate_json(response.content)
        ids = [hit.document.id for hit in hits if hit.type == "document"]
        if len(hits) != limit or len(set(ids)) != limit:
            raise RuntimeError("pagination expected a full page of distinct documents")
        return ids, response.headers.get("X-Next-Cursor")

    expected, _ = await page(20)
    first, cursor = await page(10)
    if not cursor:
        raise RuntimeError("pagination missing continuation")
    second, _ = await page(10, cursor)
    if first + second != expected:
        raise RuntimeError("pagination changed the ranked results")


def synthetic_document(i: int) -> tuple[UUID, UUID, str, str]:
    topic = ("Custody", "Dividend", "Loan", "Bond", "Expense", "Fund", "Equity", "Cash")[i % 8]
    title = f"{topic} Ledger {i}"
    content = (
        f"Portfolio {i // 2} recorded a {topic.lower()} adjustment "
        f"of EUR {10 + i} for quarter {1 + i % 4}."
    )
    return UUID(int=i + 1), UUID(int=i // 2 + 1), title, content


async def populate(db: AsyncConnection, model: Embedder, start: int, end: int) -> None:
    """Scale reads only. Bypass upload costs and batch real passage embeddings."""
    async with db.cursor() as cur:
        async with cur.copy(
            "COPY clients (id, first_name, last_name, email, description, created_at) FROM STDIN"
        ) as writer:
            for i in range(start // 2, end // 2):
                await writer.write_row(
                    (
                        UUID(int=i + 1),
                        f"Case{i}",
                        f"North{i % 200}",
                        f"case{i}@fund{i % 100}.example.org",
                        f"Portfolio review for account {i}",
                        NOW,
                    )
                )
        for offset in range(start, end, 256):
            docs = [synthetic_document(i) for i in range(offset, min(offset + 256, end))]
            texts = [chunk(title, content)[0] for _, _, title, content in docs]
            vectors = await model.passages(texts)
            async with cur.copy(
                "COPY documents (id,client_id,title,content,created_at,summary,summary_source) "
                "FROM STDIN"
            ) as writer:
                for doc in docs:
                    await writer.write_row((*doc, NOW, doc[3], "extractive"))
            async with cur.copy(
                "COPY document_chunks (document_id,ordinal,text,embedding) FROM STDIN"
            ) as writer:
                for doc, text, vector in zip(docs, texts, vectors, strict=True):
                    await writer.write_row((doc[0], 0, text, str(vector)))
            if (offset - start) % 4096 == 0:
                print(f"Indexed through document {offset + len(docs)}", file=sys.stderr, flush=True)
    await db.commit()


async def run(port: int) -> None:
    url = f"postgresql://search:search@127.0.0.1:{port}/search_scale"
    settings = Settings(
        database_url=SecretStr(url),
        api_keys=(),
        groq_api_key=SecretStr(""),
        use_fakes=False,
        local_qwen=False,
        use_fake_embeddings=False,
        embedding_threads=2,
        max_documents=500,
        database_timeout_s=5,
    )
    async with await AsyncConnection.connect(url) as db:
        if await (await db.execute("SELECT 1 FROM pg_tables WHERE schemaname='public'")).fetchone():
            raise RuntimeError("benchmark expects a new local database")
        await db.commit()
        await migrate(url, discover_migrations(MIGRATIONS_DIR))
        app = build_app(settings)
        model = make_embedder(settings)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://bench",
            ) as api,
        ):
            await seed(api, load_dataset(DEFAULT_DATASET), require_fresh=True)
            start = 0
            failed = False
            for added in (0, 1000, 20000):
                await populate(db, model, start, added)
                start = added
                await db.execute("ANALYZE")
                counts = await (
                    await db.execute("""SELECT (SELECT count(*) FROM clients),
                    (SELECT count(*) FROM documents), (SELECT count(*) FROM document_chunks)""")
                ).fetchone()
                await db.commit()
                if counts != (8 + added // 2, 18 + added, 18 + added):
                    raise RuntimeError(f"Unexpected inventory {counts}")
                queries = list(CASES)
                if added:
                    queries.append("ledger")
                    await verify_pages(api)
                warm = await measure(api, queries, 1)
                if warm["errors"]:
                    print("Warm-up errors", warm["errors"], file=sys.stderr)
                    failed = True
                for parallel in (1, 8):
                    stats = await measure(api, queries * 40, parallel)
                    print(
                        json.dumps(
                            {
                                "clients": counts[0],
                                "documents": counts[1],
                                "chunks": counts[2],
                                "pagination_checked": bool(added),
                                **stats,
                            }
                        ),
                        flush=True,
                    )
                    failed = failed or bool(stats["errors"])
            if failed:
                raise RuntimeError("one or more search probes failed")


if __name__ == "__main__":
    asyncio.run(run(int(sys.argv[1])))
