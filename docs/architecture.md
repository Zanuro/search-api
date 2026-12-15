# Architecture

Decisions referenced as D-NNN live in [`decision-log.md`](decision-log.md).

## Upload and search diagrams

### What gets summarized and stored?

The summary comes from the **original document body**. The second branch uses
the title and body to build searchable passages. Both branches start together.

```mermaid
flowchart TD
    upload["POST a title and body for a client"] --> owner{"Client exists?"}
    owner -->|No| missing["404 · Unknown client"]
    owner -->|Yes| space{"Fewer than 500 documents?"}
    space -->|No| full["409 · Make room before retrying"]
    space -->|Yes| fork["Process the document in parallel"]
    fork --> body["Body only"]
    body --> summary["Select sentences or try Qwen or GPT-OSS with local fallback"]
    fork --> split["Title + 200-word passages with 40 words of overlap"]
    split --> bge["BGE Small makes one 384-number vector per passage"]
    bge -->|Unavailable| failed["503 · Nothing saved"]
    bge -->|Success| save[("PostgreSQL · One transaction")]
    summary --> save
    save --> ready["201 · Document is searchable"]
```

The [upload service](../src/search_api/documents/service.py) checks the total
number of published documents and unfinished jobs with fewer than three failures
across all clients, including on keyless installs.
The [default cap](api.md#rate-limits-and-the-document-cap) is a soft limit.
Two simultaneous uploads can both see 499. Deleting a document frees space.
A minute reset only restores the request budget.

The default [summary](models.md) contains up to three sentences within 300
characters. [Local Qwen](development.md#local-qwen-summaries) or hosted GPT-OSS
receives up to 12,000 characters of body text when enabled. The API tries one provider.
A timeout or invalid reply falls back to local sentence selection.
[Compare the 20B and 120B results](evals/2026-12-12-holdout.md).

### File imports

```mermaid
flowchart TD
    file["PDF, DOCX or TXT"] --> size{"Over 4 MiB?"}
    size -->|Yes| parts["Send 4 MiB parts to temporary PostgreSQL rows"]
    parts --> assemble["Assemble once and delete staged bytes"]
    assemble --> parse["Extract and validate text"]
    size -->|No| parse
    parse -->|Invalid| error["Reject before saving a job"]
    parse -->|Small| regular["Existing document pipeline · 201"]
    parse -->|Large| job["Save text and return 202 with status URL"]
    job --> lease["Worker claims a 75-second lease"]
    lease --> batch["Embed up to 32 passages and save progress"]
    batch -->|More| batch
    batch -->|Interrupted| resume["Status check or maintenance resumes saved progress"]
    resume --> lease
    batch -->|Complete| summary["Summarize across sections"]
    summary --> ready["Publish document and all vectors in one transaction"]
```

The [worker](../src/search_api/uploads/jobs.py) runs in the API process. No object
store, broker or separate hosted worker is required. PostgreSQL holds each lease
and checkpoint. A stale worker cannot publish after another worker takes over.
A worker yields between batches after 35 seconds. Polling, the local recovery
loop or the daily Vercel maintenance request can resume the job. Without polling,
a hosted interruption can delay completion until maintenance runs. Each maintenance
invocation selects one job. After three embedding failures the job is marked failed.
Maintenance removes failed jobs older than a day.

For queued documents over 12,000 characters, local sentence selection condenses
successive sections before one final summary request. This covers later pages
within the generation budget. It can still omit important details.
See [limits and states](api.md#file-imports) and [ADR 0011](adr/0011-file-imports.md).

### What runs on each search?

```mermaid
flowchart TD
    q["GET /search · Default hybrid mode"] --> clients["Match name, email or description"]
    q --> scope["Identify document owner and year constraints"]
    scope --> words["Expand known purposes and search keywords"]
    scope --> cache{"Query vector in this process?"}
    cache -->|Hit| near
    cache -->|Miss| vec["Run BGE and cache a successful vector"]
    vec -->|Success| near["Compare with stored passage vectors"]
    vec -->|Unavailable| fallback["Skip vector results and flag semantic degradation"]
    words --> rank["Combine available document lists by rank"]
    near --> rank
    fallback -.-> rank
    clients --> merge["Merge clients and documents by score"]
    rank --> merge
    merge --> response["200 · Ordered hits with match evidence"]
```

Each API process keeps up to 128 successful BGE query vectors in memory.
The key is a SHA-256 digest of the exact text sent to BGE after owner resolution.
A repeat or next page can reuse that vector. A cold process, eviction of the least
recently used entry or a new query requires fresh inference. Concurrent misses
can compute the same vector twice. Failed inference never enters the cache.

PostgreSQL still compares that vector with current passages on every hybrid
document search, so uploads and deletions take effect immediately. For
`Maria Garcia 2023 tax filing`, the owner filter selects María’s records and
the model embeds `2023 tax filing`. The cost is a slower upload.
Changing the embedding model requires rebuilding stored vectors.

A missing model file, an ONNX runtime error or a malformed vector can make
[local inference](../src/search_api/embeddings/fastembed.py) unavailable. During
search the API keeps client and keyword results and sends
`X-Search-Degraded: semantic`. A database outage can still return `503`.
Requesting `type=client` or `mode=keyword` skips the model by design.

### Why the same client gets different scores

Try each query separately with `type=client` after `make seed`.
The [ranker](../src/search_api/search/ranker.py) uses the strongest matching
tier. The numbers control ordering and do not estimate probability.

| Query | Why John Doe appears | Score |
|---|---|---:|
| `John Doe` | Exact full name | 1.0 |
| `NevisWealth` | Starts a word in `john.doe@neviswealth.com` | 0.8 |
| `sustainable equity` | Both words occur in the description | 0.4 |

Many clients can share an interest. The description tier sits below even a
plausible typo in a name or email (0.5–0.7). The response includes
`matched_fields` so you can verify the evidence behind each score.

Try `address proof` in keyword mode. The [concept map](../src/search_api/search/concept_map.py)
expands this purpose to evidence such as a utility bill. Then compare
`employee shares vesting` in keyword and hybrid modes. Only hybrid retrieves
the seeded RSU grant letter.

## Overview

The [system diagram](../README.md#architecture) shows the main paths through FastAPI
and PostgreSQL. The [application factory](../src/search_api/factory.py) builds the
services from `Settings`. The document service, import worker and search service
share an embedder. Both upload paths use the same [summary settings](adr/0010-summary-profiles.md).
Unit tests can select in-memory adapters with `SEARCH_API_USE_FAKES`.

| Request | Code path |
|---|---|
| Keyed data access | [Request guard](../src/search_api/web/auth.py) checks the key, then [rate limiting](../src/search_api/web/rate_limit.py) charges the read or write budget. |
| Client records | [Client service](../src/search_api/clients/service.py) reads and writes through the client repository. |
| JSON and small files | [Document service](../src/search_api/documents/service.py) runs summarization and embedding concurrently, then commits the document and passages together. |
| Large files | [Upload routes](../src/search_api/web/uploads.py) queue extracted text. The [worker](../src/search_api/uploads/jobs.py) saves batches before publishing. |
| Search | [Search service](../src/search_api/search/service.py) retrieves candidates from PostgreSQL. The [ranker](../src/search_api/search/ranker.py) combines them in Python. |

## Package layout

```
src/search_api/
  config.py            Settings
  factory.py           composition root
  domain/              Pydantic models: Client, Document, SearchHit; errors
  clients/             service + repository port + postgres/in-memory adapters
  documents/           service + chunker + repository
  uploads/             file parser, worker, PostgreSQL and in-memory upload stores
  search/              normalizer, concept_map, ranker (pure); search repositories
  embeddings/          port, fastembed adapter, fake
  summaries/           port, Ollama adapter, Groq adapter, extractive adapter, fake
  db/                  pool, migration runner, database probe (/health)
  rate_limit/          per-key budgets in fixed windows; counter port + postgres/in-memory (D-069)
  web/                 app factory, routers, problem+json handlers, OpenAPI docs,
                       auth middleware (X-API-Key once + route body caps, D-060),
                       rate limit middleware (after the key is accepted, D-069)
  reindex.py           `make reindex`: rebuild document embeddings
  seed.py              `make seed`: golden dataset → public API (python -m search_api.seed)
migrations/            NNNN_*.sql
evals/                 eval tooling, outside the runtime package (D-059)
  datasets/            golden dataset (seed + eval queries)
  __main__.py          `make eval`: golden queries → metrics → docs/evals/ report (D-034)
  judge/               `make eval-judge`: optional local Opus adapter and per-case grades (D-047)
  benchmark.py         `make eval-scorers`; holdout.py: `make eval-holdout`
```

The runtime image and Vercel bundle exclude the evaluation package.
`evals` imports `search_api`, never the reverse (`tests/unit/test_package_boundary.py`).

## Data model

- `clients(id uuid pk, first_name, last_name, email, description,
  social_links text[], created_at)` with a unique index on `lower(email)`, trigram indexes on
  folded identity fields and full-text search on the description.
- `documents(id uuid pk, client_id fk → clients on delete cascade, title, content, summary,
  summary_source, tags text[], created_at, search_tsv tsvector generated: title A, tags B,
  content C)` + GIN index.
- `document_chunks(document_id fk, ordinal, text, embedding vector(384))` + HNSW (cosine) index.
  When an unscoped vector query finds no passage at the 0.67 floor, PostgreSQL retries
  with exact distances for up to 25,000 stored passages. Above that size it skips the
  retry entirely. Searches scoped by owner or year use exact distances within that filter. See the [failure and measured trade-off](evals/064-scale.md).
- [File imports](../migrations/0012_imports.sql) use `import_parts` for temporary bytes,
  `import_jobs` for text, leases and progress, and `import_chunks` for staged vectors.
  Search reads only published records. Deleting a client also clears its pending imports.
- `rate_limit_windows(key_fingerprint, bucket, window_start, hits)`, primary key on the first
  three. One upsert per keyed request also deletes that key's older windows for the bucket, so
  the table holds about two rows per used key (D-069).

## Deletion (D-052)

The API deletes one primary key within a transaction. The indexed foreign keys
cascade from clients to documents to chunks, including the underlying search
indexes. Reindex acquires a row lock after inference and skips any document
that has since disappeared. The in-memory adapters share one document store
per client repository and perform the same cascade without yielding.

## Search pipeline (D-003, D-005, D-006, D-010, D-011, D-014)

1. Normalise `q` (trim, collapse spaces, length 1–200).
   An explicit `client_id` restricts both document channels to one UUID and skips
   name parsing and client results. Otherwise, for compound document queries,
   resolve an exact owner name and restrict both document
   channels to those owners before ranking (D-084). Both channels require all explicit
   years in the indexed title or body before selecting the top candidates (D-096).
   A generated tag cannot supply a missing year. The pool probes each connection on
   checkout to replace stale sessions (D-087).
2. Skip the excluded type when `type` is set. Take up to 200 client candidates and up to 120 per document channel; client-only search skips the document channels and the model. The client, keyword and semantic (embed, then nearest) channels run at once, each on its own pooled connection; a failure in one cancels the others (D-066).
3. Score clients by exact match, word starts, trigram similarity and description full-text search.
   An exact multiword name or email suppresses suggestions based solely on a typo.
4. Expand document terms with the concept map, then retrieve the nearest embedded passages.
   Keep the best passage per document. The cosine floor is 0.67 for agreement or when the
   keyword list is empty. Adding a new document to a nonempty keyword list requires 0.75
   ([ADR 0012](adr/0012-semantic-evidence.md)). Fuse the lexical
   and semantic rankings using [RRF](adr/0001-hybrid-document-search.md) (k=60). Scale the
   best document to 0.7 when both channels agree and to 0.4 otherwise, below exact and word-start
   client matches (D-036, D-064). When the model fails, the semantic channel is skipped, the
   page is marked `X-Search-Degraded: semantic` and documents rank on keywords alone (D-065).
5. Merge by score, prefer clients on ties, then prefer newer records, keeping the best 200.
6. Page through that window, whatever the `type`: the cursor is an offset bound to the query,
   type, client ID, mode, ordered hit ids and degraded state, and a changed window is a 422 ([ranked pages](adr/0009-pagination.md),
   D-062). Return up to `limit` hits with `matched_fields`, `matched_terms` and a highlight for
   documents. For PDF content matches in the requested slice, stream the text and
   page offsets in one query. Resolve the matching passage before enforcing the
   page size in bytes. Citations have no effect on ranking ([D-115](decision-log.md#d-115-cite-passages-in-extracted-pdf-text)).

## External services

| Service | Port | Real adapter | Fake | Needed for |
|---|---|---|---|---|
| Embeddings | `Embedder` | fastembed bge-small (in-process ONNX, `SEARCH_API_EMBEDDING_THREADS` threads; D-071) | scripted unit vectors | document create, search, reindex |
| Summaries | `Summarizer` | Ollama Qwen or Groq `openai/gpt-oss-20b` | scripted | document create (optional) |
| Database | repositories | psycopg 3 async pool | in-memory (search candidates: scripted per query, plain substring match otherwise; D-063) | everything |
| Database | `RequestCounter` | one upsert per keyed request | in-memory | per-key rate limits |

## Runtime topologies

- **Local / reviewers:** `docker compose up` → `db` (pgvector/pgvector:pg17) + `api` (migrations on
  start, model baked into the image). No keys needed. Local Qwen is opt-in.
- **Deployed** on [Vercel with Neon Postgres 18](adr/0005-vercel-neon.md). Data operations
  require a [reviewer key](adr/0006-reviewer-keys.md), and each key has a read and a write
  budget counted in Neon (60 reads and 30 writes per minute, D-099). The demo has a soft
  cap of 500 documents (D-070). A Groq key enables GPT-OSS 20B on new uploads.
  [ADR 0010](adr/0010-summary-profiles.md) covers provider selection.
