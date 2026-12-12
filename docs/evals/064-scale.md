# Warm search at 20,018 documents

**All 1,360 timed searches passed after a retrieval fix.** The first two builds of
the corpus exposed a missing result. A fast HTTP 200 response could hide that error.
The benchmark checks the returned objects on every request.

## Fresh database after the fix

| Clients | Documents | In flight | Passed | p50 ms | p95 ms | p99 ms | Successful requests/s |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 18 | 1 | 200/200 | 6.60 | 7.69 | 8.15 | 152.99 |
| 8 | 18 | 8 | 200/200 | 19.88 | 33.20 | 35.30 | 375.94 |
| 508 | 1,018 | 1 | 240/240 | 8.89 | 10.53 | 15.68 | 111.79 |
| 508 | 1,018 | 8 | 240/240 | 27.40 | 41.06 | 47.90 | 272.41 |
| 10,008 | 20,018 | 1 | 240/240 | 34.74 | 82.25 | 82.97 | 21.57 |
| 10,008 | 20,018 | 8 | 240/240 | 66.26 | 136.56 | 157.51 | 102.51 |

The seed result clears the [local 300 ms target](../SCOPE.md#quality-targets).
At the largest size with eight in flight, the slowest query by p95 was
`Maria Garcia proof of address` at 157.51 ms. Both larger portfolios passed the page
continuity check. [Raw measurements](064-scale.json) include per-query timings,
the failing baseline, the replay on that database and a separate fresh run.

## Why the first runs failed

On two independently built indexes, `employee shares vesting` missed the RSU grant
on all 80 timed attempts per run at 20,018 documents. The other five queries passed.
This was a semantic-only hit. On the second database, exact cosine distance placed
the grant first (similarity 0.7556). HNSW returned a ledger first (0.6450), below the
0.67 floor. The grant was absent from all 120 candidates. Expanding HNSW search
breadth from 120 to 480 still missed it. At 720 the planner switched to a full scan.

The [PostgreSQL adapter](../../src/search_api/search/postgres_documents.py) now
retries with exact distances when no unscoped semantic candidate reaches the
existing floor and the entire inventory fits within 25,000 passages. The cap
counts chunks, so long documents use more of the budget. The [boundary test](../../tests/db/test_document_candidates.py)
checks that a larger inventory skips the scan completely. On 20,018 passages,
`EXPLAIN ANALYZE` showed that lowering the test cap to 20,017 skipped the distance
scan. The inventory check still reads up to the cap plus one row.

All 480 timed probes passed on that same database after the fix. The replay and
fresh build had different cache and maintenance states, so their times cannot
isolate the cost of the retry. A genuine no-match can now cost an extra database
round trip and scan. HNSW can still miss a hit if another candidate clears the
floor or the corpus exceeds the cap. Owner-scoped reads already use exact search.

The [four regression reports](061-modes.md) and [independent report](063-independent.md)
matched before and after the change, apart from run labels. The 12 strict misses
on the new portfolio remain. This benchmark only checks six specific queries.

## Reproduce

From the repository root with uv, Make and a local Docker socket, run

```sh
make setup
mkdir -p build
make benchmark > build/scale.jsonl
```

The [launcher](../../scripts/scale.sh) starts pgvector on PostgreSQL 17 with
a temporary data directory and a random loopback port. Allow
several minutes for real passage embeddings and indexing. A first run may download
the model. The [runner](../../evals/scale.py) refuses an existing schema, applies
the migrations and creates the eight demo clients and 18 documents through the API.
It adds two short ledger records per synthetic client across eight topics, via
bulk copy with real BGE vectors. Each record occupies one passage. Inventory counts
are checked after each load. Bulk copy bypasses the 500-document upload cap.
The hosted demo and its limits are unchanged. The launcher removes its database on exit.

Each stage runs `ANALYZE`, warms each query once, then runs 40 cycles per worker
setting, with one or eight requests in flight. A worker sends a new request as
soon as the last one finishes. Every timed call uses hybrid `GET /search` with
`limit=10`. The two larger stages include a common word matching all added records.

| Query | Pass condition |
|---|---|
| `NevisWealth` | John Doe is first by email. |
| `address proof` | The electricity bill appears in the first three hits. |
| `Maria Garcia proof of address` | The only document hits are María’s bank statement and water invoice. |
| `employee shares vesting` | The RSU grant appears in the first three hits through semantic search. |
| `quantum chromodynamics` | No hits. |
| `ledger` | Ten ledger documents. Outside timing, two pages of ten must equal the first twenty in order, without gaps or duplicate IDs. |

HTTP failures, degraded responses, invalid payloads and wrong results count as
failures. A failed check causes a nonzero exit. The latency columns use nearest-rank
percentiles of successful calls. The final JSON also reports latency across all attempts. Throughput divides successful calls by wall time,
including failures and validation. Per-query p99 is the slowest of only 40 samples.

## Limits

Python 3.12.0 on an Apple M3 Pro with 12 CPU cores and 18 GiB of RAM. Docker had
12 CPUs and 4.1 GB of RAM. FastAPI ran in-process through HTTPX ASGI with the
real ten-connection pool, SQL, pgvector and two ONNX threads per model. The timings
include request handling and response serialization. They exclude TLS, network
transit to the API, hosted authentication, rate limiting, startup and ingestion.
Repeated short records stress common words and clusters of similar vectors.
Long files, changing traffic and concurrent writers need separate measurements.
Use the [independent portfolio](063-independent.md) for broader relevance evidence.
