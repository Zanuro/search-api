# Nevis Search API: presenter walkthrough

A speaking guide for presenting the take-home project, answering panel questions and planning
later improvements. Every claim points to a file in the repository. Paths are relative to the
repo root (`search-api/`). "D-NNN" refers to an entry in `docs/decision-log.md`. "ADR NNNN"
refers to `docs/adr/NNNN-*.md`.

Live demo: https://nevis-search-api.vercel.app (playground at `/`, Swagger at `/docs`,
`X-API-Key` header). The key is shared privately. Never put it on a slide.

The original measurements below are from TASK-048. See the [latest evaluation](requirements-review.md)
and [upload and search diagrams](architecture.md#upload-and-search-diagrams).
The request limits reflect TASK-068.

### Five key facts

1. **One Postgres does everything.** `pg_trgm` for typos and fragments, full-text search for
   keywords, `pgvector` for local `BAAI/bge-small-en-v1.5` embeddings. No search engine, no LLM
   at search time (D-002, D-024).
2. **Clients are matched by tiers.** Exact 1.0; every query word starts a word of the name or
   email 0.8 (D-061); typo 0.5–0.7; description 0.4 (D-032).
3. **Documents are hybrid.** Concept-map keywords plus embeddings, fused by RRF (k = 60),
   a cosine floor of 0.67, raised to 0.75 for extra documents alongside keyword hits. A document scores at most 0.4 unless both channels agree,
   and at most 0.7 when they do, so a name or email match always lists first (D-036, D-064).
4. **Measured, with a caveat.** Golden recall@5 went 0.17 → 0.89 → 1.00 on 18 queries that also
   guided tuning. Held-out queries went 5/17 → 15/17 after the concept-map gaps (D-072).
5. **Hosted on Vercel + Neon behind a private key.** One shared fictional workspace. Each key gets
   60 reads and 30 writes per minute. The soft cap is 500 documents (D-099, D-070). Open `/health`
   first to absorb the cold start.

---

## Contents

1. [Pitch: 30 seconds and 2 minutes](#1-pitch)
2. [The problem and how the brief maps to what was built](#2-the-problem-and-the-brief)
3. [Architecture and module layout](#3-architecture)
4. [Request flows, step by step](#4-request-flows)
5. [Data model and Postgres features](#5-data-model-and-postgres)
6. [Key decisions and trade-offs](#6-key-decisions-and-trade-offs)
7. [Testing strategy, evaluation and workflow](#7-testing-evaluation-and-workflow)
8. [Deployment and running locally](#8-deployment-and-running-locally)
9. [Five-minute demo script](#9-demo-script)
10. [Likely panel questions](#10-likely-panel-questions)
11. [Known limitations and optimization roadmap](#11-limitations-and-roadmap)
12. [Glossary](#12-glossary)

---

## 1. Pitch

### 30-second version

> Wealth advisors need one search box that finds a client from a fragment of a name, email or
> company, and finds a document by what it is *for*, not just the words it contains. I built a
> FastAPI service on a single Postgres that does both. Clients are matched in four tiers:
> exact, word start, typo-tolerant trigram and description. Documents are found two ways at once:
> keyword search expanded with a small KYC concept map, and semantic search over local
> embeddings. The two lists are combined with reciprocal rank fusion, and a document never
> outranks a name or email match. Both examples from the brief rank first. A golden-set
> evaluation took document recall@5 from 0.17 to 1.00, and 15 of 17 held-out queries pass. It
> runs offline in Docker Compose and is deployed on Vercel with Neon.

### 2-minute version

1. **Problem.** An advisor types `NevisWealth` and expects John Doe, whose email is
   `john.doe@neviswealth.com`. They type `address proof` and expect a utility bill, even though
   the bill never says "address proof" (`docs/assignment/README.md`).
2. **Shape.** Three required endpoints from the brief (`POST /clients`,
   `POST /clients/{id}/documents`, `GET /search`). I added reads, deletes, health, pagination,
   per-key rate limits, Swagger and a browser playground (`docs/api.md`).
3. **One database.** Postgres holds the records *and* every search index: `pg_trgm` for typos
   and fragments, full-text search for keywords, `pgvector` for embeddings. A document and its
   vectors are written in one transaction, so a new document is searchable as soon as the POST
   returns (ADR 0007, D-002, D-024).
4. **Search design.** Retrieval is SQL; ranking is pure Python and unit-tested (D-014).
   Clients score 1.0 / 0.8 / 0.5–0.7 / 0.4 by tier (D-032); 0.8 needs every query word to start
   a word of the name or email, so `ann` finds Ann, not Joanna (D-061). Documents combine a
   keyword channel and a semantic channel with reciprocal rank fusion, k = 60, and a cosine floor
   of 0.67 so unrelated queries return nothing (D-036, ADR 0001). The best document scores 0.4
   without agreement between the channels and 0.7 with it, below every name or email match
   (D-064). The three channel queries run at once (D-066).
5. **Why a concept map.** An embedding spike showed that no small local model reliably links
   "address proof" to "utility bill" (`docs/spikes/2026-12-11-embedding-models.md`). That link
   is compliance knowledge, so it lives in a reviewed, versioned map of twelve concepts
   (`src/search_api/search/concept_map.py`). Matches are explained in `matched_terms`.
6. **Summaries.** Local Qwen has a 30-second deadline and hosted GPT-OSS has 5 seconds. Either falls
   back to local sentence selection on failure ([ADR 0010](adr/0010-summary-profiles.md)).
7. **Evidence, not anecdotes.** `make eval` replays 18 golden queries through the real API on a
   fresh Postgres. The metrics went 0.17 → 0.89 → 1.00 recall@5 as the concept map and then the
   semantic channel were added (`docs/evals/README.md`). I am explicit that the same small set
   informed tuning, so it guards against regressions rather than proving generalisation (D-036).
   A held-out set of 17 queries, committed before the next concept-map change, went from 5 to 15
   passing (D-072).
8. **Hardening after an audit (PRD 006).** Word-start client matching, a document ceiling below
   identifiers, search that degrades to keywords with `X-Search-Degraded: semantic` when the
   model fails (D-065), per-key budgets counted in Postgres (D-069), and one pagination rule for
   every search (D-062).
9. **Delivery.** Every choice with real alternatives is in a decision log (D-001 to D-078) with
   a "revisit if" trigger. Work went PRD → task → test-first → one PR per task
   (`AGENTS.md`, `docs/development-history.md`).

---

## 2. The problem and the brief

### What the brief asks (paraphrase in `docs/assignment/README.md`)

| # | Brief item | Required? |
|---|---|---|
| 1 | Client search on email, name or description. `NevisWealth` → `john.doe@neviswealth.com` | Yes |
| 2 | Document search by *similar terms*. `address proof` → document containing `utility bill` | Yes |
| 3 | Quick summary of a document | Optional |
| 4 | `POST /clients`, `POST /clients/{id}/documents`, `GET /search?q=` returning an array | Yes |
| 5 | REST conventions, proper status codes, API docs | Yes |
| 6 | Repo, docker-compose, tests, README with example queries and responses | Yes |
| 7 | Deployed with credentials for reviewers | Bonus |
| 8 | Judged on implementation **and decision-making trade-offs** | Evaluation |

### Requirements → endpoints → evidence

Source: `docs/SCOPE.md` (R1–R13) and `docs/requirements-review.md`.

| ID | Requirement | Where it lives | Evidence |
|---|---|---|---|
| R1 | Create client → 201 | `POST /clients`, `src/search_api/web/clients.py` | `tests/unit/test_create_client_api.py` |
| R2 | Create document → 201 with `created_at` | `POST /clients/{client_id}/documents`, `src/search_api/web/documents.py` | `tests/unit/test_create_document_api.py` |
| R3 | Search returns an array of clients and documents | `GET /search`, `src/search_api/web/search.py` | `tests/db/test_search_api.py` |
| R4 | `NevisWealth` → John Doe | client tiers, `src/search_api/search/matching.py` | `docs/evals/2026-12-12-search-no-tags.md` (rank 1) |
| R5 | `address proof` → utility bill | concept map + hybrid, `src/search_api/search/concept_map.py`, `ranker.py` | same report (rank 1) |
| R6 | Proper HTTP codes (201, 401, 404, 409, 422, 429, 503, 500) | `src/search_api/web/problems.py` | `tests/unit/test_openapi_docs.py`, `tests/unit/test_auth.py` |
| R7 | API documented | `/docs`, `/openapi.json`, `docs/api.md` | `tests/unit/test_openapi_docs.py` validates OpenAPI 3.1 (D-030) |
| R8 | docker-compose, offline, no keys | `compose.yaml`, `Dockerfile` | clean-clone run in `docs/development-history.md` (TASK-020) |
| R9 | Tests for core logic and edge cases | `tests/` | 829 unit and 167 DB tests at TASK-048 (`docs/requirements-review.md`) |
| R10 | README with example queries and responses | `README.md`, `docs/examples.md` | nine examples matched live and local responses (TASK-020) |
| R11 | Optional summary | `src/search_api/summaries/` | `tests/unit/test_summaries.py`, `tests/integration/test_groq.py` |
| R12 | Deployed with credentials | Vercel + Neon, `api/index.py` | `tests/live/test_smoke.py` (8 checks) |
| R13 | Trade-offs documented | `docs/decision-log.md`, `docs/adr/` | 77 decisions (D-001 to D-078; D-067 was never assigned), 9 ADRs |

### Scope assumptions (state these up front)

From `docs/SCOPE.md`:

- One advisor workspace. Every caller sees every client. No multi-tenancy (D-017).
- Email is unique ignoring case; a duplicate is `409` (D-012, D-027).
- Documents accept JSON or [PDF, DOCX and TXT uploads](api.md#file-imports). Scanned pages require prior OCR.
- English only (D-021).
- Demo scale: hundreds to low thousands of documents. A local load check went to 5,018 documents
  (`docs/evals/2026-12-12-search-pages.md`), and a latency check to 20,000 (D-066). The hosted
  workspace holds at most 500 (D-070).
- Out of scope: update endpoints, OCR, multi-tenancy, multilingual and external queues.

### Where the implementation deliberately differs from the sketch

Say these before someone finds them (`docs/requirements-review.md`):

- Path parameter is named `client_id`, not `id`. URLs and payloads are identical (D-057).
- `description` and `social_links` follow the sketch since API 0.4: an omitted description is
  `""`, and a social link is any non-blank string (D-068).
- Search hits extend the response model (`type`, `score`, `matched_fields`, `matched_terms`,
  `highlight`). The brief explicitly allows extending models.

---

## 3. Architecture

### Diagram

```mermaid
flowchart TB
    subgraph Callers
        PG["Playground at /"]
        SW["Swagger UI at /docs"]
        CURL["curl / API clients"]
    end

    subgraph API["FastAPI app (src/search_api/web)"]
        AUTH["auth.py: X-API-Key middleware + route body limits"]
        RL["rate_limit.py: per-key read and write budgets"]
        R1["clients.py"]
        R2["documents.py"]
        R3["search.py"]
        PROB["problems.py: RFC 9457 problem+json"]
    end

    subgraph Services["Use cases"]
        CS["ClientService"]
        DS["DocumentService"]
        SS["SearchService"]
    end

    subgraph Pure["Pure logic, no I/O"]
        NORM["normalizer.py"]
        CMAP["concept_map.py"]
        MATCH["matching.py: client tiers"]
        RANK["ranker.py: tiers, RRF, merge"]
        CHUNK["chunker.py: 200 words, 40 overlap"]
        PAGE["domain/paging.py: cursors"]
    end

    subgraph Ports["Ports with real and fake adapters"]
        CREPO["ClientRepository"]
        DREPO["DocumentRepository"]
        CCAND["ClientCandidateRepository"]
        DCAND["DocumentCandidateRepository"]
        EMB["Embedder: fastembed bge-small"]
        SUM["Qwen or GPT-OSS with extractive fallback"]
    end

    subgraph PGDB["Postgres: pg_trgm, FTS, pgvector, unaccent"]
        T1[("clients")]
        T2[("documents + search_tsv")]
        T3[("document_chunks + vector(384)")]
        T4[("rate_limit_windows")]
    end

    GROQ["Ollama or Groq (optional)"]

    PG --> AUTH
    SW --> AUTH
    CURL --> AUTH
    AUTH --> RL
    RL --> T4
    RL --> R1 & R2 & R3
    R1 --> CS
    R2 --> DS
    R3 --> SS
    CS --> CREPO
    DS --> CS
    DS --> SUM
    DS --> CHUNK
    DS --> EMB
    DS --> DREPO
    SS --> NORM
    SS --> CMAP
    SS --> CCAND
    SS --> DCAND
    SS --> EMB
    SS --> RANK
    SS --> PAGE
    CCAND --> MATCH
    SUM -.-> GROQ
    CREPO --> T1
    DREPO --> T2 & T3
    CCAND --> T1
    DCAND --> T2 & T3
```

### Module layout (`src/search_api/`)

| Folder / file | What it does | Read first |
|---|---|---|
| `config.py` | Settings from env vars with prefix `SEARCH_API_` | `Settings` |
| `factory.py` | Composition root: the **only** place that picks real or fake adapters | `build_app` |
| `web/` | Routers, auth, problem+json errors, OpenAPI tweaks, playground and Swagger assets | `app.py`, `search.py` |
| `domain/` | Pydantic models (`Client`, `Document`, `SearchHit`), errors, paging cursors | `search.py`, `paging.py` |
| `clients/` | Client service, repository port, Postgres and in-memory adapters | `service.py` |
| `documents/` | Document service, chunker, repository port and adapters, `reindex` | `service.py` |
| `search/` | Pure normalizer, concept map, matching, ranker; Postgres and in-memory candidate adapters | `service.py`, `ranker.py` |
| `embeddings/` | `Embedder` port, `FastEmbedder` (ONNX, in-process), `FakeEmbedder` | `fastembed.py` |
| `summaries/` | `Summarizer` port, Ollama, Groq, extractive, fallback wrapper, fake | `groq.py`, `fallback.py` |
| `db/` | Connection pool, SQL migration runner, health probe | `pool.py`, `migrations.py` |
| `rate_limit/` | Per-key budgets in fixed clock windows; counter port with Postgres and in-memory adapters (D-069) | `__init__.py` |
| `seed.py`, `reindex.py` | Load golden data through the API; rebuild embeddings | |

Outside the package: `migrations/` (10 SQL files), `api/index.py` (Vercel entry point),
`evals/` (the `make eval*` harness, metrics, reports, judge and benchmarks, D-059) with
`evals/datasets/search_golden.json` (8 clients, 18 documents, 18 queries), `compose.yaml`,
`Makefile`, `Dockerfile`.

### The port / adapter / fake pattern, in plain words

- A **port** is an interface (a Python `Protocol`) that says *what* the code needs, for example
  "give me client candidates for this query" (`src/search_api/search/candidates.py`).
- An **adapter** is one way to provide it. The Postgres adapter runs SQL; the in-memory adapter
  does the same thing with Python lists (for search, it returns scripted candidates instead of
  re-implementing the SQL matching, D-063).
- A **fake** is an adapter built for tests: deterministic, offline, fast.
- One **factory** (`src/search_api/factory.py`) chooses which adapters to plug in, based on
  settings.

| Port | Real adapter | Fake / in-memory | Chosen by |
|---|---|---|---|
| `ClientRepository` | `clients/postgres.py` | `clients/in_memory.py` | `SEARCH_API_USE_FAKES` |
| `DocumentRepository` | `documents/postgres.py` | `documents/in_memory.py` | same |
| `ClientCandidateRepository` | `search/postgres.py` | `search/in_memory.py` | same |
| `DocumentCandidateRepository` | `search/postgres_documents.py` | `search/in_memory_documents.py` | same |
| `Embedder` | `embeddings/fastembed.py` | `embeddings/fake.py` | `USE_FAKES` or `USE_FAKE_EMBEDDINGS` |
| `Summarizer` | `ollama.py` or `groq.py` wrapped in `fallback.py` | `summaries/extractive.py`, `summaries/fake.py` | [summary settings](adr/0010-summary-profiles.md) |
| `DatabaseProbe` | `db/health.py` Postgres probe | in-memory probe | `USE_FAKES` |
| `RequestCounter` | `rate_limit/postgres.py` (one upsert per keyed request) | `rate_limit/in_memory.py` | `USE_FAKES` |

**Why it matters (say this):**

1. **Fast, hermetic tests.** The unit lane runs with no Docker, network or keys
   (`tests/unit/wiring.py` builds the whole app over in-memory adapters).
2. **Fakes cannot drift silently.** The same contract tests in `tests/contracts/` run against
   the in-memory adapter (unit lane) and the Postgres adapter (DB lane). The search Fakes do not
   imitate Postgres matching: a test scripts the candidates a query returns, and matching is
   tested only against Postgres in `tests/db` (D-063).
3. **Swappable infrastructure.** An OpenSearch adapter could replace the keyword channel without
   touching ranking or the API (D-024).
4. **Graceful degradation.** Either generator falls back to local extraction. Neither the
   service nor the router knows which one ran; `summary_source` records it.

This is a project rule, not a one-off: `AGENTS.md` non-negotiable 5 ("External services behind a
port + Fake").

### Retrieval in SQL, ranking in Python (D-014)

The repositories return candidate lists with raw signals. All decisions (tiers, fusion,
thresholds, cross-type merge) are pure functions in `search/matching.py` and
`search/ranker.py`. That makes the part that needs the most tuning the easiest to unit test and
change, without a running database.

---

## 4. Request flows

### 4.0 What every data request goes through

`src/search_api/web/auth.py`:

1. **API key** (only when `SEARCH_API_API_KEYS` is set): exactly one `X-API-Key` header; its
   SHA-256 digest is compared in constant time against every configured key. Failure → `401` with
   `WWW-Authenticate: ApiKey`. `/health` and docs stay public (D-040, ADR 0006).
2. **Auth runs before the body is read.** One pure ASGI middleware (`RequestGuard`) checks the
   key once, then counts bytes as the body streams; over 1 MiB of JSON → `413` (D-051, D-060).
3. **Rate limit** (only with keys): `KeyRateLimit` (`web/rate_limit.py`) spends one request of the
   key's budget with one upsert into `rate_limit_windows`: `GET` from 60 a minute, `POST` and
   `DELETE` from 30 a minute. Over budget → `429` with `Retry-After`, before the route runs
   (D-099). The table stores a SHA-256 fingerprint, never the key.
4. **Validation** by Pydantic models in `domain/`. Every bad field is reported at once in a `422`
   problem with `errors[]` (D-012).
5. **Errors** are mapped once in `web/problems.py`: `ClientNotFound`/`DocumentNotFound` → 404,
   `DuplicateEmail` and `DocumentLimitReached` → 409, `DatabaseUnavailable`/`EmbeddingUnavailable`
   → 503, `InvalidCursor` → 422, anything else (including a SQL or data error, D-058) → generic
   500 with no stack trace. Search never sees `EmbeddingUnavailable`: it degrades to keywords
   instead (D-065).

### 4.1 `POST /clients`

| Step | What happens | File |
|---|---|---|
| 1 | Auth, body bound and write budget | `web/auth.py`, `web/rate_limit.py` |
| 2 | Validate `ClientCreate`: names trimmed 1–100; email checked by `email-validator` (no DNS), ≤ 254, stored **as submitted**; description ≤ 2,000, `""` when omitted or `null`; ≤ 10 social links, each any non-blank text; NUL rejected | `domain/clients.py` (D-027, D-068) |
| 3 | Mint `uuid4` id and UTC `created_at` | `clients/service.py` |
| 4 | `INSERT` (parameterised SQL) | `clients/postgres.py` |
| 5 | Unique index `clients_email_lower_key` on `lower(email)` fires on a duplicate → `DuplicateEmail` → `409` | `migrations/0002_clients_email_unique.sql` |
| 6 | Generated columns compute folded search fields; GIN indexes update in the same statement | `migrations/0004_client_search.sql` |
| 7 | `201` + `Location: /clients/{id}` | `web/clients.py` |

Talking point: uniqueness is enforced by the database, not by a "check then insert" race.

### 4.2 `POST /clients/{client_id}/documents`

```mermaid
sequenceDiagram
    participant C as Caller
    participant W as web/documents.py
    participant S as DocumentService
    participant CS as ClientService
    participant SUM as Summarizer
    participant E as Embedder
    participant DB as Postgres
    C->>W: POST title, content
    W->>W: auth, 1 MiB bound, write budget, validate DocumentCreate
    W->>S: create(client_id, body)
    S->>CS: get(client_id)
    CS-->>S: client or 404
    S->>DB: count documents (409 at the cap)
    par summary and embedding run together
        S->>SUM: summarize(content)
        Note over SUM: Qwen (30 s) or GPT-OSS (5 s), validated JSON.<br/>Timeout, error or bad output gives extractive summary.
        SUM-->>S: summary, source, tags
    and
        S->>S: chunk(title, content): 200 words, 40 overlap
        S->>E: passages(chunks)
        E-->>S: 384-d unit vectors (or 503)
    end
    S->>DB: one transaction: INSERT document + INSERT chunks
    DB-->>S: commit (FK guards a deleted client)
    S-->>W: Document
    W-->>C: 201, Location /documents/{id}
```

Step by step:

1. **Auth, size bound, validation.** `title` trimmed 1–300 chars; `content` non-blank, ≤ 100,000
   chars and stored **verbatim** (no trimming, D-028); NUL rejected (`domain/documents.py`).
2. **Client check and cap first.** `ClientService.get` parses the id; malformed or unknown →
   `404`. A workspace already holding `SEARCH_API_MAX_DOCUMENTS` (500) documents → `409`
   `Document limit reached` (D-070). Both happen **before** any call to Groq or the model
   (`documents/service.py`, `docs/api.md`). Steps 3 and 5–6 then run at the same time in one
   `asyncio.TaskGroup`; if one fails, the other is cancelled (D-071).
3. **Summary** (`summaries/`):
   - With neither generator enabled, `ExtractiveSummarizer` keeps up to three
     selected sentences within 300 characters, tags `[]` (`summaries/extractive.py`, D-089).
   - With `SEARCH_API_LOCAL_QWEN=true`, Ollama runs Qwen3 4B locally. A failure goes
     directly to extraction even if a Groq key exists.
   - Otherwise with a Groq key, `FallbackSummarizer` wraps `GroqSummarizer` in `asyncio.timeout(5 s)`
     (`summaries/fallback.py`). Groq gets a system prompt with the rules and a user message that
     is the JSON object `{"document": content[:12000]}`, `temperature: 0`, JSON output mode
     (`summaries/groq.py`, `config.py`).
   - Both adapters validate the generated payload with
     `extra="forbid"`, a summary of 1–600 chars with no NUL, and 1–8 lowercase tags of ≤ 40 chars.
   - Timeout, network error, non-2xx or invalid output → warning log (no content) → extractive
     summary. The upload still returns `201` (D-038, ADR 0003).
4. **Tags** from either generator such as `["utility bill", "proof of address"]` are stored and indexed
   at weight B in keyword search (ADR 0004, D-039).
5. **Chunking.** `chunk(title, content)`: 200-word passages, 40-word overlap, each prefixed with
   the title (`documents/chunker.py`, D-018). Reason: bge-small reads at most 512 tokens.
6. **Embeddings.** `FastEmbedder.passages` runs the ONNX model in a worker thread
   (`asyncio.to_thread`) with `SEARCH_API_EMBEDDING_THREADS` ONNX threads (the CPU count up to 8;
   Vercel keeps 2, D-071), loads it lazily once per process, and checks every vector: 384
   dimensions, finite, unit length. Anything else → `EmbeddingUnavailable` → `503`
   (`embeddings/fastembed.py`).
7. **One transaction.** `PostgresDocumentRepository.add` inserts the document row and all chunk
   rows on one pooled connection, committed together (`documents/postgres.py`, `db/pool.py`,
   ADR 0007). If the client was deleted in between, the named foreign key
   `documents_client_id_fkey` turns into a `404`.
8. **Immediately searchable.** `search_tsv` is a generated column and the GIN and HNSW indexes
   update on insert, so the next search sees the document (`migrations/0005`, `0007`, `0009`).
9. `201` + `Location: /documents/{id}`.

Why this order: the slow, failure-prone work (LLM, model inference) happens **before** a database
connection is borrowed, so a slow Groq call never holds a connection or a lock.

### 4.3 `GET /search`

Entry: `web/search.py` → `SearchService.search` (`search/service.py`).

| Step | What happens | File / constant |
|---|---|---|
| 1. Parse | NFKC, control chars → spaces, trim, collapse whitespace; 1–200 chars else `422` on `q`. `type` ∈ {client, document}; `limit` 1–100, default 20 | `search/normalizer.py`, `domain/search.py` |
| 2. Guard | No letter or digit (`@@@`, `%`) → `[]` without touching the DB | `is_searchable` |
| 3. Window | Every search builds a ranked **window** of up to 200 hits; `type=client` skips the document channels and the embedding call. Steps 4, 6 and 7 run at the same time, each on its own pooled connection (D-066) | `SEARCH_WINDOW = 200` |
| 4. Client tiers | One SQL query measures signals; `to_candidate` picks the tier | `search/postgres.py`, `search/matching.py` |
| 5. Concept expansion | Find purpose phrases; produce evidence phrases + context | `search/concept_map.py` |
| 6. Document lexical | FTS on title (A), tags (B), content (C) + OR-ed evidence phrases | `search/postgres_documents.py` |
| 7. Document semantic | Reuse the cached query vector or run BGE. Read the 120 nearest passages by cosine, best passage per doc. Model down → skip this channel, rank on keywords, mark the page degraded | `_NEAREST`, `CANDIDATE_POOL = 120`, `_semantic` (D-065) |
| 8. Context rule | If the purpose had extra words (a name, a year), semantic hits must also be lexical hits | `service.py` (D-035, D-036) |
| 9. Fusion | Apply the 0.67 floor (0.75 for extra documents alongside keyword hits); RRF `1/(60 + position)` per channel; normalise | `search/ranker.py` |
| 10. Merge | Clients and documents by score; ties → clients first, then newest | `merge` (D-011) |
| 11. Page | Offset cursor bound to the window's ordered ids and to whether it was degraded; 3 MB page budget | `domain/paging.py` (ADR 0009, D-065) |
| 12. Respond | JSON array; headers `X-Next-Cursor`, `X-Search-Window: 200`, `X-Search-Degraded: semantic` when the model was down | `web/search.py` |

#### Client tiers (D-032, `search/ranker.py`)

| Score | Tier | Rule | Example |
|---|---|---|---|
| 1.0 | exact | `q` equals email, first name, last name, or full name in either order | `Rossi Sofia` |
| 0.8 | substring | every query word starts a word of first name, last name or email, not the top-level domain alone (D-061) | `NevisWealth`, `tanaka-family-office` |
| 0.5–0.7 | fuzzy | trigram similarity ≥ 0.3 on full name or email words; score = 0.5 + 0.2 × similarity | `Jon Doe` → 0.609 (`docs/examples.md`) |
| 0.4 | description | every non-stop word of `q` is in the description (English FTS, stemmed) | `vineyard` |

Bands do not overlap, so a typo can never outrank a real substring match. All text is folded
with `search_fold` = `lower(unaccent(x))` so `maria garcia` finds María García.

#### Document scoring (D-036, ADR 0001, `search/ranker.py`)

- Each channel is sorted by its own score. Position *p* (from 1, ties share a position)
  contributes `1 / (60 + p)`.
- A document's fused score is the sum over channels; then divided by the best fused score.
- **Ceiling rule:** if at least one document appears in *both* channels, the best document scores
  **0.7**, the top of the client typo band, so it never outranks a name or email match (0.8,
  1.0; D-064). If none does, document scores are capped at **0.4**, the same as a client
  description match.
- Lexical evidence supplies the highlight when available; a semantic-only hit shows an unmarked
  excerpt and has `matched_terms: []`.

#### Paging (ADR 0009, D-050, D-062)

- **Every search** (`type=client`, `type=document` or mixed) recomputes a fixed window on each
  request (≤ 200 client candidates, ≤ 120 per document channel, ≤ 200 hits). The cursor is an
  offset plus a SHA-256 digest of the query, filter and the **ordered list of ids** in the
  window. If the window changed (new data), the cursor is rejected with `422` and the caller
  restarts. No server-side session storage.
- **Document inventories** (`GET /clients/{client_id}/documents`) use a **keyset** cursor on
  `(created_at, id)`. Stable under inserts, can walk every document.
- Cursors are checksummed, not secret-signed: they detect mistakes, they do not grant access.
  Auth applies on every page (`domain/paging.py` docstring).

### 4.4 Worked example: `NevisWealth`

Expected response (`docs/examples.md`):

```json
[{"type": "client", "score": 0.8, "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}}]
```

Why exactly this:

1. **Normalise:** `NevisWealth` stays as typed; it has letters, so it is searchable.
2. **Fold in SQL:** `search_fold('NevisWealth')` → `neviswealth`; the trigram threshold is set to
   0.3 for this transaction (`search/postgres.py`, `_PREPARE`).
3. **Patterns:** one word → LIKE pattern `%neviswealth%` for the index (with `%`, `_` and `\`
   escaped) and the word-start regex `(^|[^[:alnum:]])neviswealth` (D-061; for the email it
   also may not start the top-level domain).
4. **Signals for John Doe:** the generated column `search_identity` is
   `john doe john.doe@neviswealth.com` (`migrations/0004_client_search.sql`).
   - exact? No: `neviswealth` is not the email, a name or the full name.
   - every term starts a word of a name or the email? **Yes**: `neviswealth` follows the `@`.
     → **substring tier, 0.8**.
   - which fields hold a term? Only `email` → `matched_fields: ["email"]`.
   - description FTS? `plainto_tsquery('neviswealth')` is one token. The description says
     "Nevis Wealth" as two words, so it does not match, and `description` is not reported.
5. **Near miss rejected:** Noah Wealthy's trigram similarity to `neviswealth` is 0.25, below 0.3
   (D-032).
6. **Documents:** no purpose phrase, so no expansion; no document contains `neviswealth`; no
   passage clears the 0.67 cosine floor. The document list is empty (the golden eval's top
   results show only `john_doe`, `docs/evals/2026-12-12-search-pages.md`).
7. **Merge:** one hit. Window size 1, so no `X-Next-Cursor`.

Talking point: the brief's example is satisfied by an **identifier** rule, not by AI. That is
deliberate: names and emails are identifiers, where character matching beats semantics (D-006).

### 4.5 Worked example: `address proof`

On a fresh local seed, the expected order starts with the electricity bill (`jd_utility`), bank
statement (`mg_bank`), tenancy agreement (`lo_lease`), water and gas invoice (`mg_water`).
On the shared demo, look for the March bill among the first three hits. Other bills can rank first.
Here is the local bill excerpt.

```json
{"type": "document", "score": 0.4,
 "matched_fields": ["title", "content"],
 "matched_terms": ["utility bill", "electricity bill"],
 "highlight": "<mark>Electricity</mark> <mark>bill</mark> March 2024 — Con Edison <mark>electricity</mark> <mark>utility</mark> <mark>bill</mark> for the service <mark>address</mark> …",
 "document": {"title": "Electricity bill March 2024", "...": "..."}}
```

Why each result appears:

1. **Clients:** no client has both `address` and `proof` in name/email or description; no
   trigram match ≥ 0.3. No client hits.
2. **Concept expansion** (`expand` in `search/concept_map.py`): `address proof` is a trigger of
   the *proof of address* concept. It yields 12 evidence phrases including utility bill, electricity bill,
   gas bill, water bill, gas invoice, council tax bill, bank statement, mortgage statement,
   tenancy agreement, residential lease, residential rental agreement and apartment lease. Context is empty because every query
   word belongs to the trigger.
3. **Keyword channel** (`search/postgres_documents.py`):
   - The plain query `address & proof` matches **no** document (none contains "proof"). That is
     why `matched_terms` lists only evidence phrases, not `address proof` itself. The API never
     claims the document contains words it does not (D-035).
   - Evidence phrases are matched as **adjacent words** (`phraseto_tsquery`), OR-ed into one
     query with the custom `tsquery_or_agg` aggregate so the GIN index still serves it
     (`migrations/0006_tsquery_or_agg.sql`).
   - Rank = 0.5 × the **sum** of `ts_rank` over each matched phrase (`EXPANSION_WEIGHT = 0.5`).
   - **Electricity bill:** title has "electricity bill", content has "utility bill" → two
     phrases → highest rank. Summing was chosen because one `ts_rank` over the OR-ed query let
     the water and gas invoice beat it (D-035).
   - **Bank statement**, **tenancy agreement**, **water and gas invoice**: one phrase each,
     ordered by `ts_rank` (title weight A counts most).
4. **Semantic channel:** the query is embedded and the 120 nearest passages fetched, but none
   clears the 0.67 floor. On the spike's toy documents bge-small scored only 0.57–0.59 for its
   top hits on `address proof` (`docs/spikes/2026-12-11-embedding-models.md`), and D-036
   deliberately "leaves the weaker purpose associations to the curated phrases". The 0.4 top
   score in `docs/api.md` confirms that no document matched in both channels.
5. **Fusion:** only one channel, so the best fused score is `1/61` and the **0.4 ceiling**
   applies. Derived from the formula in `ranker.py` (not a recorded measurement): positions 1–4
   give 0.4, 0.4 × 61/62, 0.4 × 61/63, 0.4 × 61/64, about 0.40, 0.39, 0.39, 0.38.
6. **Highlight:** `ts_headline` marks both the query words and evidence words, which is why
   `address` is marked in the bill's content.

Variations worth showing (D-035):

- `proof of income 2023` → only the 2023 tax return; `2023` becomes required context.
- `Rossi address proof` → nothing, rather than everyone's bills.
- `utility bill` → the bill only. Expansion is one-way: evidence never expands back to purposes.

Talking point: the brief's second example is solved by **explainable domain knowledge**, and the
response tells the advisor why the bill matched. Embeddings are the safety net for paraphrases
like `employee shares vesting` → RSU grant letter (cosine 0.756 in D-036).

---

## 5. Data model and Postgres

### Tables (`migrations/`)

| Table | Columns | Notes |
|---|---|---|
| `clients` | `id uuid pk`, `first_name`, `last_name`, `email`, `description`, `social_links text[]`, `created_at` | unique index on `lower(email)` (0002) |
| | generated: `search_name`, `search_identity`, `search_email_words` (text), `search_description` (tsvector) | all folded by `search_fold`; 3 trigram GIN + 1 FTS GIN index (0004) |
| `documents` | `id`, `client_id fk → clients ON DELETE CASCADE`, `title`, `content`, `created_at`, `summary`, `summary_source ('extractive'\|'llm')`, `tags text[]` | index `(client_id, created_at DESC, id DESC)` for listing and cascades (0003, 0008) |
| | generated: `search_tsv` = title (A) ‖ content (C) ‖ tags (B) | GIN index (0005, 0009) |
| `document_chunks` | `(document_id, ordinal) pk`, `text`, `embedding vector(384)` | FK cascade; HNSW index with cosine ops (0007) |
| `rate_limit_windows` | `(key_fingerprint, bucket, window_start) pk`, `hits` | per-key request counts; SHA-256 fingerprint, never the key (0010, D-069) |
| `schema_migrations` | `version`, `applied_at` | migration ledger (`db/migrations.py`) |

Deleting a client cascades to documents and chunks in one statement (D-052).

### Postgres features used

| Feature | Used for | Where |
|---|---|---|
| `pg_trgm` | typo tolerance (`similarity`, `%` operator) and fast `LIKE '%term%'` via `gin_trgm_ops` | `0004_client_search.sql`, `search/postgres.py` |
| `unaccent` | accent folding in an `IMMUTABLE` wrapper `search_fold` so it can feed generated columns and indexes | `0004` |
| Full-text search (`tsvector`, `tsquery`) | stemmed keyword search with per-field weights, `ts_rank`, `ts_headline` snippets | `0005`, `search/postgres_documents.py` |
| Custom text search config `search_english` | English stemmer with `unaccent` in front, so `ts_headline` can still mark `María` for `maria` | `0005` (D-033) |
| `plainto_tsquery` / `phraseto_tsquery` | user text is always plain words; operators like `&`, `\|`, `!` are never interpreted | `search/postgres_documents.py` |
| Custom aggregate `tsquery_or_agg` | OR many evidence phrases into one indexable tsquery | `0006` |
| `pgvector` + HNSW (`vector_cosine_ops`) | nearest-passage search; `hnsw.ef_search` set per query | `0007`, `_NEAREST` |
| Generated `STORED` columns | indexes always in step with writes, no triggers or reindex jobs | `0004`, `0005`, `0009` |
| Transaction-local `set_config` | trigram threshold and `ef_search` scoped to one query | `search/postgres.py`, `postgres_documents.py` |
| Foreign keys with `ON DELETE CASCADE` | no orphans; atomic deletes | `0003`, `0007` |

Measured index behaviour: on 20k synthetic clients every client WHERE branch was a bitmap index
scan at about 0.1 ms; the evidence OR query was a BitmapOr of two GIN scans at 0.15 ms on 20k
documents (D-032, D-035).

### Why Postgres over Elasticsearch / OpenSearch

Source: `docs/spikes/2026-12-11-search-engine-options.md`, D-002, D-024, ADR 0007.

| | Postgres (chosen) | Elasticsearch / OpenSearch |
|---|---|---|
| Lexical relevance | `ts_rank`, no true BM25 | BM25, analyzers: **better** |
| Synonyms | concept map in code | `synonym_graph`: native |
| Highlighting | `ts_headline` | built-in: better |
| Source of truth | same DB: FKs, unique email, transactions | needs a primary store too → dual write |
| Compose for reviewers | one light container | JVM, roughly 1–2 GB RAM, plus Postgres |
| Hosting next to Vercel | Neon free tier with pgvector and pg_trgm | paid (OpenSearch Serverless, Elastic Cloud) or tiny sandbox |
| Build time in a 10–14 h budget | lowest | estimated +2–4 h |

The one-line answer: **ES would win on relevance tooling, but costs a second system, dual-write
consistency and a heavy, paid deploy. Postgres covers every required behaviour with one service,
and retrieval sits behind ports so an OpenSearch adapter can replace the keyword channel later.**
Revisit triggers: more than about 1M chunks, p95 over 300 ms, need for BM25F / learning to rank,
or the company already runs Elastic (D-024).

---

## 6. Key decisions and trade-offs

| Decision | Alternatives | Why | Revisit if | D-# |
|---|---|---|---|---|
| Python 3.12 + FastAPI | Flask, Django REST, Litestar | OpenAPI and typed 422s for free; async I/O | n/a | D-001 |
| One Postgres for data and all search | ES/OpenSearch; SQLite | one container, transactions, managed equivalent on Neon | > ~1M chunks, p95 > 300 ms, BM25F needed | D-002, D-024 |
| Hybrid: lexical + semantic, fused by RRF | vectors only; lexical only; weighted sum; cross-encoder | spike: vectors miss `address proof`; lexical misses paraphrases; RRF needs no score calibration | eval shows a channel hurting MRR | D-003, D-036 |
| Local fastembed `bge-small-en-v1.5` (384-d, quantized, 67 MB) | hosted embeddings; bigger local models | offline, no keys, deterministic, fits Vercel; bigger models were not better in the spike | paraphrase recall stalls | D-004, D-041 |
| Curated KYC concept map (10 concepts) | LLM query expansion at search time; embeddings only; generic synonyms | domain knowledge, deterministic, explainable in `matched_terms` | map too big to review → generate candidates offline with an LLM | D-005, D-035 |
| Client tiers: exact > word start > trigram > description | embed client profiles; `ILIKE` only; any substring at 0.8 | identifiers need character matching; typos via trigram; `ann` should not rank Joanna with Ann | advisors search for the second half of compound names | D-006, D-032, D-061 |
| Cosine floor 0.67 + 0.4 ceiling without agreement | lower floor; always normalise to 1.0 | empty result for nonsense; documents not above exact client matches | held-out paraphrases fall below floor | D-036 |
| Documents top out at 0.7 with agreement | identifier clients first in the merge; absolute document scores | one constant; name or email matches always list first; the list stays sorted by score | typo matches crowd out strong documents | D-064 |
| Retrieval in SQL, ranking in pure Python | one big SQL ranking query | ranking unit-testable without a DB | candidate pools must be huge | D-014 |
| psycopg 3 + plain SQL migrations, no ORM | SQLAlchemy + Alembic | search SQL is the core; ORM would hide it | > ~10 tables | D-013 |
| JSON summaries at ingest, 5 s hosted or 30 s local | on read with cache; queue + worker | serverless can't run reliable background work; free at read time | bulk uploads / ingest latency matters | D-008, ADR 0002 |
| Qwen3 4B or Groq `openai/gpt-oss-20b` + extractive fallback | extraction only | owner wanted an open model; fallback keeps offline and reliable | quality poor on long docs; fallback rate high | D-007, D-038, ADR 0003 |
| LLM tags indexed at weight B | concept map only; second classifier call | free from the same call; generalises beyond the map | tags prove misleading | D-009, D-039 |
| Typed hits in a top-level array | envelope `{results,total}`; two endpoints | keeps the brief's array contract; self-describing union | n/a | D-010 |
| One merged list by score, clients first on ties | fixed sections; RRF across types | advisor typing a name expects the client first | documents buried under weak clients | D-011 |
| RFC 9457 problem+json for all errors | FastAPI default `{detail}` | one stable error shape; docs generated from the same objects | house error format exists | D-012, D-030 |
| Malformed id → 404, not 422 | 422 for bad UUID | either way no such resource exists | n/a | D-028, `docs/api.md` |
| Static `X-API-Key`, off locally, required on Vercel, checked once in one middleware | OAuth/JWT; Vercel password; a custom route class | works in curl and Swagger; fails closed in prod | per-advisor isolation needed | D-017, D-040, D-042, D-060 |
| Per-key budgets in Postgres (60 reads/min, 30 writes/min) and a 500-document cap | in-process counters; hosted Redis; Vercel firewall | holds across serverless instances with no new service | more keys or real traffic | D-099, D-070 |
| Search degrades to keywords when the model fails; uploads stay fail-closed | `503` for the whole search; store documents without vectors | names, emails and the concept map still work; a document without vectors would be invisible to meaning | long model outages | D-065 |
| Three search channels run at once | sequential; `asyncio.gather` | latency of the slowest channel, not the sum; `TaskGroup` cancels the others on failure | more than 50 searches in flight per instance | D-066 |
| Keep bge-small after a 21-configuration benchmark | `gte-base`; multilingual e5 | no model that fits Vercel did clearly better in English | multilingual requirement → int8 `multilingual-e5-small` | D-073 |
| Only a lost connection is a 503; other DB errors 500 | every `psycopg.Error` a 503 | a SQL bug should not look like an outage that invites retries | n/a | D-058 |
| Fixed 200-hit window for every search; keyset only for document lists | offset paging; server-side sessions; a second (keyset) cursor for client-only search | stable pages; fusion independent of page size; stateless; one search rule | deeper relevance browsing needed | D-050, D-062, ADR 0009 |
| Vercel + Neon, model bundled | container host; download model at cold start | free, HTTPS; bundle fit and loaded in 0.34 s | bundle over limit or cold start > 10 s | D-016, D-041, ADR 0005 |
| Permanent delete by id with FK cascade | soft delete | soft delete would need filtering in every channel | real customer data, retention rules | D-052 |
| Access logs disabled | custom redacting formatter | `q` can contain names and emails | per-route metrics needed | D-043 |
| Golden-set eval on the mixed list | per-type ranks; hit@k; eyeballing | measures what the advisor sees, catches burial | > ~200 queries; graded relevance | D-015, D-034 |
| Agentic delivery: PRD → tasks → PR per task | ad-hoc commits | traceable decisions; `main` always green | overhead dominates small fixes | D-020 |

---

## 7. Testing, evaluation and workflow

### Test lanes

| Lane | Command | What it covers | Infrastructure | Latest recorded count |
|---|---|---|---|---|
| Unit | `make test` | API contracts, validation, ranking, paging, auth, rate limits, summaries, fakes, doc links | none: in-memory adapters, no network | 829 passed, local and Docker (TASK-048) |
| Contract | inside unit and DB lanes | same behaviour suite for in-memory and Postgres adapters (search: ordering and caps only; matching is DB-only, D-063) | `tests/contracts/` | |
| Database | `make test-db` | SQL, migrations, rollback, search over real Postgres | throwaway pgvector container on port 55433, tmpfs | 167 passed (TASK-048) |
| Integration | `make test-integration` | real ONNX model over golden data; real Groq when keyed | testdb + model; Groq optional | 2 passed, 2 Groq checks skipped keyless (TASK-048); 4 passed keyed (TASK-024) |
| E2E local | `make test-e2e-local` | full walkthrough incl. creates, paging, deletes, outage | disposable Compose | 43 passed (TASK-048) |
| E2E hosted | `make test-e2e` | reads and expected rejections on the reviewer alias | live deployment | 40 checks (`docs/demo.md`) |
| Live smoke | `make test-live` | health, Swagger, 401s, both examples, semantic, no-match | live deployment, GET only | 8 checks (TASK-024) |
| Browser | `make test-playground` | Chromium flows, mobile layout, Swagger with third-party requests blocked | disposable stack | (TASK-031, TASK-034) |
| Green gate | `make check && make test`, `make docker-test` | ruff format, ruff lint, `ty` types, unit tests | local + clean container; CI runs check, test and test-db | `.github/workflows/ci.yml` |

Defaults exclude `integration` and `live` markers (`pyproject.toml`).

### Golden-set evaluation (`make eval`)

How it works (D-034, `evals/`):

1. Recreate an empty Postgres (`evaldb`, tmpfs, port 55434).
2. Migrate, then seed 8 clients and 18 documents **through the API**, in process, with the real
   model.
3. Run 18 golden queries through `GET /search?limit=100`. Score the **one mixed list** the advisor
   sees.
4. Write `docs/evals/<date>-search.{md,json}`. The CLI refuses a non-empty database.

Metrics and targets (`docs/SCOPE.md`):

| Metric | Meaning | Target |
|---|---|---|
| Document recall@5 | share of expected documents in the first 5 results, averaged over document queries | ≥ 0.90 |
| MRR | 1 / rank of the first relevant result, averaged over queries with expectations | ≥ 0.70 |
| Client top-1 | share of client queries whose first result is the expected client | ≥ 0.90 |
| Brief examples | both targets in the top 3 | hard assertion |
| Latency | `GET /search` p95 < 300 ms locally, warm model | |

How the numbers evolved (all in `docs/evals/`):

| Stage | Report | Recall@5 | MRR | Client top-1 | Passing |
|---|---|---:|---:|---:|---:|
| Lexical only (original baseline) | `2026-12-12-search.md` | 0.17 | 0.56 | 0.86 | 11/18 |
| + concept map | `2026-12-12-search-concept-map.md` | 0.89 | 0.91 | 0.86 | 17/18 |
| + semantic channel + RRF | `2026-12-12-search-hybrid.md` | 1.00 | 0.97 | 1.00 | 18/18 |
| No tags vs full Groq tags | `2026-12-12-search-no-tags.md`, `-tags.md` | 1.00 / 1.00 | 0.970588 both | 1.00 | 18/18 |
| After pagination (dataset v2) | `2026-12-12-search-pages.md` | 1.00 | 0.97 | 1.00 | 18/18 |
| Word-start client matching | `2026-12-12-search-word-starts.md` | 1.00 | 0.97 | 1.00 | 18/18 |
| Concept-map gaps | `2026-12-12-search-concept-map-gaps.md` | 1.00 | 0.97 | 1.00 | 18/18 |
| Document ceiling 0.7 | `2026-12-12-search-document-ceiling.md` | 1.00 | 0.97 | 1.00 | 18/18 |

The held-out set improved from 5/17 to 15/17 in D-072 and 17/17 in TASK-054.
It now serves as a regression test. See the [eval index](evals/README.md).

What to say about each step:

- Baseline failures were exactly the purpose and paraphrase queries, as the spike predicted.
- The concept map fixed six of the seven; only `employee shares vesting` still failed.
- The semantic channel fixed the paraphrase; the 0.4 ceiling fixed `vineyard` (Sofia Rossi now
  first on the client-first tie).
- Word-start matching, the concept-map gaps and the 0.7 document ceiling left every golden
  result identical: they fixed problems the golden set did not contain (`q=a` returning every
  client, held-out purposes, a document able to outrank `NevisWealth`).
- The remaining MRR gap (0.9706, not 1.0) is entirely `source of wealth`, where the first relevant
  document ranks second behind Sofia's client description (`docs/evals/2026-12-12-scorers.md`).
- Tags tied on metrics but changed the list: with tags the pension statement entered the
  `address proof` results (`docs/evals/2026-12-12-search-tags.md`). Kept because they can surface
  unseen document types at no extra call (D-039).

Latency (warm, local, single client, so not capacity claims): p95 7.7 ms at TASK-011 (D-036),
18.5 ms at TASK-012, 23.0 ms at TASK-020, and 131 ms at TASK-024 while other Docker checks ran
(`docs/development-history.md`). After the channels ran concurrently (TASK-045, D-066), mixed
golden searches through local uvicorn took 10.3–11.0 ms p95. TASK-048 measured the Compose stack
at p95 8.4–9.3 ms (3 runs of 180 golden searches). All under the 300 ms target. A local scale check with 3,000 extra
clients and 5,000 extra documents measured `address proof` at 30.5 ms p95
(`docs/evals/2026-12-12-search-pages.md`).

Beyond ranking (optional, not gates):

- **Embedding model benchmark** (TASK-049, D-073): `make eval-embeddings` runs 21 model
  configurations through the same pipeline on golden, held-out and multilingual sets. It keeps
  bge-small for English (`docs/evals/2026-12-12-embeddings.md`, panel question 31).
- **Scorer audit** (TASK-026): deliberately broken inputs to prove the metrics catch errors
  (`docs/evals/2026-12-12-scorers.md`).
- **Held-out summary benchmark** (TASK-027): 96 Groq calls, 12 new fictional documents, two
  prompts × two models. All variants kept the required facts; the 120B model showed no advantage,
  so the 20B default stayed (`docs/evals/2026-12-12-holdout.md`).
- **Advisory LLM judge** (TASK-025, ADR 0008): opt-in Opus grading with positive and negative
  controls. It found the most important summary issue: a superseded payment amount
  (`docs/evals/2026-12-12-judge.md`). Never a CI gate, because grades vary run to run.

**Honest caveat (say it before you are asked):** 18 queries on 18 documents, and the same set
informed tuning. These numbers detect regressions; they do not prove generalisation (D-036,
ADR 0001). The 17 held-out queries are a fairer estimate, but I wrote them too, over the same 18
documents.

### Workflow

- **Plan:** 6 PRDs in `.prds/` (core API, hybrid search, summaries, deploy, hosting reliability,
  post-audit precision and simplicity).
- **Slice:** 49 tasks in `.tasks/`, each a vertical slice with acceptance criteria.
- **Build:** one task = one branch = one PR, test-first (red → green → refactor), green gate
  locally and in Docker, `Verified:` block listing unit, runtime, storage and external layers
  (`AGENTS.md`).
- **Record:** every real choice goes into the decision log with alternatives and a "revisit if";
  history is never edited, only superseded (e.g. D-031 → D-032, D-029 → D-045). D-075 records
  the final status of entries still marked `proposed`. Cross-cutting choices also get an ADR.
- **Check links:** `tests/unit/test_doc_links.py` fails the gate on any broken relative link or
  heading anchor in the README and `docs/` (D-077).
- **Measure:** any ranking change runs `make eval` and commits the report.
- **Agents:** built with coding agents under these rules (D-020). The rules, not the agent, are
  what keep quality: failing test first, fakes for external services, no `Any`, no PII in logs.

---

## 8. Deployment and running locally

### Hosted (ADR 0005, D-016, D-041, D-042, `docs/deployment.md`)

| Piece | Detail |
|---|---|
| Compute | Vercel Python function, region `fra1`, `maxDuration` 60 s, all paths rewritten to `api/index.py` (`vercel.json`) |
| Database | Neon Postgres 18 (Frankfurt) with `vector`, `pg_trgm`, `unaccent`. Runtime uses the **pooled** URL; release uses the **direct** URL |
| Model | `bge-small` snapshot bundled with the function (`includeFiles: model/**`); five SHA-256 digests checked before release |
| Fail-closed start | `api/index.py` exits unless API keys are set, the DB URL has a real host and the bundled model exists |
| Summaries | GPT-OSS 20B when a Groq key is configured, otherwise extractive |
| Limits | 60 reads and 30 writes per minute per key, counted in Neon; at most 500 documents (D-099, D-070) |
| Embedding threads | 2 on Vercel unless `SEARCH_API_EMBEDDING_THREADS` is set (D-071) |
| Release | `make deploy` (`scripts/deploy.sh`): clean tree → stage runtime and model → verify digests → `make migrate` → in-process `make seed` → `vercel deploy --prod` → verify alias → `make test-live` |
| Migrations | Plain SQL files, each in its own transaction, recorded in `schema_migrations`; idempotent re-runs. The next release applies `0010_rate_limit_windows` |
| Rotation | add a second comma-separated key, deploy, distribute, remove the old one, deploy, confirm 401 |
| Recovery | manual, fix forward by default; Instant Rollback could restore retired keys (D-046) |

**Cold start, recorded numbers only:**

| Observation | Value | Source |
|---|---|---|
| Bundled model load (preview) | 0.34 s | D-041 |
| First HTTP request (preview) | 3.36 s | D-041 |
| Warm embedding median (preview) | 17.04 ms | D-041 |
| First production health check | 0.37 s | `docs/deployment.md` |
| First authenticated search / next | 1.80 s / 0.11 s | `docs/deployment.md` |
| First / repeat semantic search after idle (TASK-024) | 7.606 s / 0.125 s | `docs/development-history.md` |

Two things can be cold: the Vercel worker (loads the model on first search) and Neon (scales to
zero after 5 minutes idle on the free tier, per the spike). **Before a demo, open `/health` and
run one keyed search.**

### Local (no keys, no `.env`)

```sh
make seed     # build, start, migrate and load 8 fictional clients and 18 documents
open http://localhost:8000/        # playground, no key needed locally
open http://localhost:8000/docs    # Swagger
make down     # stop, keep data
```

Developer commands (`Makefile`):

| Command | Purpose |
|---|---|
| `make setup` | `uv sync` |
| `make check` / `make test` / `make docker-test` | green gate |
| `make test-db` / `make test-integration` | DB lane / real model and optional Groq |
| `make eval` | golden-set report into `docs/evals/` (`EVAL_DATASET=evals/datasets/search_heldout.json` for held-out) |
| `make eval-embeddings` | opt-in embedding model benchmark |
| `make serve` | local uvicorn with reload (after `make db-up && make migrate`) |
| `make reindex` | re-embed stored documents after a model or chunking change |
| `make db-psql` | psql shell |

Optional: set `SEARCH_API_GROQ_API_KEY` to get LLM summaries and tags locally; set
`SEARCH_API_API_KEYS` to try authentication (`.env.example`).

---

## 9. Demo script

About five minutes. Use the playground for the story and Swagger for the contract.

For a shorter review, search `Maria Garcia proof of address`. Expand **Why this matched**
on the invoice, then open María’s profile and choose **Evidence**. The address group links to
the water invoice and bank statement. Check the original before accepting either. The
checklist looks for whole phrases from five purposes in the loaded titles and contents.
It can miss paraphrases or include a document that only mentions a requested item.
**Load more** extends the review when a client has more documents.

### Before you start (2 minutes beforehand)

- Open https://nevis-search-api.vercel.app/health. Expect `{"status":"ok","database":"ok"}`.
  If `503`, wait a few seconds and retry (Neon waking up).
- In the playground, **Connect** with the reviewer key and run one search to warm the model.
- Have the repo open at `docs/decision-log.md` and `docs/evals/README.md`.
- Use fictional data only; the hosted workspace is shared and every key can delete.
- Budget: the script below sends about 18 reads and, with the optional write step (a two-document
  sample and its deletion), 4 writes.
  One key allows 60 reads and 30 writes per minute, so do not rehearse with the same key
  in the minute before (0.4.0; `docs/api.md`).

### Script

| Time | Action | What to point out |
|---|---|---|
| 0:00 | Playground, search `NevisWealth` | John Doe, score 0.8, `matched_fields: ["email"]`. Substring tier on the email domain. Identifiers use character matching, not AI. |
| 0:40 | Search `Jon Doe`, then `maria garcia` | Typo → fuzzy tier 0.609. Accents folded → María García at 1.0. |
| 1:10 | Search `address proof`, expand **Why this matched**, then **View JSON** | `matched_terms: ["utility bill", "electricity bill"]`, highlight with `<mark>`. The query words are *not* in the bill; the concept map explains the match. Four documents: bill, bank statement, tenancy agreement, water and gas invoice. |
| 2:00 | Search `employee shares vesting`, choose **Compare documents**, then search `cap table` | RSU grant letter with `matched_terms: []`: semantic-only hit, capped at 0.4. This is what embeddings add. `cap table` scores 0.7: both channels agree, and that is still below any 0.8 name or email match (D-064). |
| 2:30 | Search `Rossi`, then filter to documents | Mixed list: Sofia Rossi (client, 1.0) then her certificate of inheritance (0.4). `type=document` keeps only the certificate. |
| 3:00 | Search `quantum chromodynamics` | `[]`. The 0.67 floor stops "vectors always return something". |
| 3:20 | Swagger `/docs`: **Authorize**, show `GET /search` responses and `POST /clients` errors | Typed union `ClientHit \| DocumentHit`; every error is `application/problem+json`. Try `q` blank → 422 with `field: "q"`. Optionally POST John Doe's email again → 409. |
| 4:00 | Optional write: playground **Sample generator**, set **Documents** to 2, **Create sample**; search the prefilled domain word (e.g. `harbourlight-capital`), then one of the listed purposes; delete the client | Invented company domain, so the domain search finds the client at 0.8 (D-061, D-081). The hint showed 3 writes (1 client + 2 documents). Each document is searchable immediately after POST (one transaction, generated columns) by its purpose, e.g. `proof of income`. Delete cascades. |
| 4:30 | Repo: eval index and decision log | 0.17 → 0.89 → 1.00 recall@5 on the tuned golden set; previously held-out 5/17 → 17/17; every decision has alternatives and a revisit trigger. |

### The same requests with curl

Keep the key in an environment variable; never type it on screen. Pattern from
`docs/examples.md`:

```bash
BASE=https://nevis-search-api.vercel.app
key() { printf 'X-API-Key: %s\n' "$SEARCH_API_LIVE_KEY"; }

curl -s "$BASE/health"
key | curl -s -H @- "$BASE/search?q=NevisWealth"
key | curl -s -H @- "$BASE/search?q=address+proof"
key | curl -s -H @- "$BASE/search?q=employee+shares+vesting"
key | curl -s -H @- "$BASE/search?q=cap+table"                # 0.7: both channels agree
key | curl -s -H @- "$BASE/search?q=Rossi"
key | curl -s -H @- "$BASE/search?q=Rossi&type=document"
key | curl -s -H @- "$BASE/search?q=quantum+chromodynamics"
key | curl -si -H @- "$BASE/search?q="                      # 422 problem+json
curl -si "$BASE/search?q=NevisWealth"                        # 401, WWW-Authenticate: ApiKey
key | curl -si -H @- "$BASE/search?q=Rossi&limit=1"          # note X-Next-Cursor header
```

For writes, prefer a local stack (`make seed`, no key) so shared data stays intact
(`docs/demo.md` section 4).

### Backup plan

If the hosted demo is slow or down, open the [offline playlist](demos/index.html)
from the checkout or run locally with `make seed`. The [video guide](../README.md#demos)
links each case directly.

---

## 10. Likely panel questions

**1. How would this scale to millions of documents?**
The design holds to roughly a million chunks; past that or past 300 ms p95 is the documented
trigger to revisit (D-024). The steps, in order: (a) move summarisation and embedding off the
request into a queue so ingest scales independently (D-008 revisit); (b) tune HNSW and partition
by tenant so each index stays small; (c) the client, keyword and semantic queries already run
concurrently (D-066); (d) add read replicas for
search; (e) if keyword relevance needs BM25 or the corpus is very large, swap the keyword channel
for an OpenSearch adapter behind the existing port. The ranker and API do not change. Evidence so
far: 5,018 documents locally at 30.5 ms p95 for `address proof`, a small warm sample only
(`docs/evals/2026-12-12-search-pages.md`).

**2. How would you add multi-tenancy, so an advisor only sees their clients?**
Today it is one shared workspace by design (`docs/SCOPE.md`, ADR 0006). I would add an
`advisor_id` (or firm id) to `clients`, derive it from a real identity (OAuth/OIDC instead of
shared keys), and enforce it twice: in every repository query and with Postgres row-level
security as a backstop. Documents and chunks inherit it via the client FK. Cursors already
re-apply authorisation on every page (ADR 0009), so paging would not leak.

**3. What about PII and GDPR?**
What exists: access logs are off because `q` can hold names or emails (D-043); migration errors
log only the message and SQLSTATE, not row values (`db/migrations.py`); secrets are `SecretStr`
and never logged (`config.py`); delete is real and cascades to chunks (D-052), which supports the
right to erasure; hosted generation sends document text to Groq when enabled
(`docs/deployment.md`). What is missing for real data: per-advisor access, audit logs, retention
policy, a DPA with any LLM vendor (or a self-hosted model), encryption-at-rest review, and
redaction before any LLM call.

**4. Why not Elasticsearch or OpenSearch?**
ES is better at BM25, synonyms and highlighting. But it is a second system: it still needs a
primary store for FKs and unique emails, so dual writes; a 1–2 GB JVM in reviewers' Compose; and
no free hosting next to Vercel. Postgres covers every required behaviour in one service. I
borrowed ES ideas inside Postgres (synonym map, email tokenising, RRF, `ts_headline`) and kept
retrieval behind ports so the swap stays possible (D-024, spike).

**5. Why reciprocal rank fusion?**
Keyword scores (`ts_rank`) and cosine similarities are on unrelated scales. A weighted sum needs
calibration that breaks when data changes. RRF uses only positions, `1/(60 + rank)`, so both
channels contribute without a shared scale. It is about ten lines of pure Python and easy to test
(D-003, ADR 0001). k = 60 is the commonly used default; it damps the gap between rank 1 and 2.

**6. How do you evaluate relevance?**
`make eval` replays golden queries through the real API on a fresh database and scores the mixed
list: recall@5, MRR, client top-1, plus per-query expectations like "this key in the top 3" or
"empty" (D-034). Every ranking change commits a before/after report. An optional LLM judge with
controls gives a second opinion but is never a gate (ADR 0008).

**7. Isn't the eval overfit to 18 queries?**
Yes, and I say so in the docs: the set informed tuning, so it is a regression guard, not proof of
generalisation (D-036). A held-out set of 17 queries was committed before the next concept-map
change and measured on both sides: 5/17 → 15/17 (D-072). It is still small and I wrote it, over
the same documents. Next steps: queries written by someone else, graded relevance and nDCG
(D-034 revisit), and click or feedback logs from advisors.

**8. Why is "address proof" handled by a hand-written map? Doesn't that scale badly?**
The spike showed 8 small embedding models, including larger ones, failed to reliably put utility
bills first (`docs/spikes/2026-12-11-embedding-models.md`). The link is compliance knowledge.
The KYC vocabulary is small and high value, so a reviewed, versioned map is predictable and
explainable. It scales by generating candidates offline with an LLM and reviewing them in, not by
calling an LLM per search (D-005). LLM tags at ingest also generalise beyond the map (D-039).

**9. What are the LLM failure modes and how are they handled?**
Timeout, network error, non-2xx, malformed JSON, schema violation, oversize output, NUL
characters: all become `SummaryUnavailable` or a timeout and fall back to the extractive summary
within the 5-second deadline; the upload still succeeds (`summaries/fallback.py`,
`summaries/groq.py`). Harder: plausible but wrong content. The judge found a superseded payment
amount presented first (`docs/evals/2026-12-12-judge.md`). Mitigations: `summary_source` is
returned, the original is always kept, tags are documented as suggestions, and there is **no LLM
at search time**, so ranking is deterministic.

**10. Prompt injection?**
The document goes in the user role as a JSON-encoded value; instructions live in the system role
and say the document is untrusted data. Output must match a strict schema (`extra="forbid"`,
length and tag limits) and the source is set by our code, not the model. The worst a successful
injection can do is a wrong summary or tags on that one document; it cannot call tools, reach
other records or change the schema. Tests cover injection, truncation and log privacy
(`tests/unit/test_groq.py`, ADR 0003). The held-out benchmark included two embedded requests to
fabricate income (`docs/evals/2026-12-12-holdout.md`).

**11. How does pagination work, and why two schemes?**
One scheme per kind of list. A document list is a plain inventory, so it uses a keyset cursor,
stable under inserts. Search cannot page a fused list by slicing, because fusion scores depend on
the whole list, so every search, `type=client` included, recomputes a fixed window (≤ 200 hits)
and binds the offset to a digest of the ordered ids; if the window changes, the cursor gets `422`
and you restart (ADR 0009, D-050, D-062). No server sessions, works on serverless.

**12. Consistency: is a new document searchable immediately? What if something fails halfway?**
Yes. The document and its chunks commit in one transaction; FTS vectors are generated columns and
the GIN and HNSW indexes update on insert (ADR 0007). The LLM and embedding run *before* the
transaction, so failure there writes nothing. The FK catches a client deleted in between. Reindex
locks a row only after inference and skips deleted documents (D-052).

**13. What does it cost to run?**
Embeddings are local, so no per-call cost. Search makes no LLM call. The demo runs on Neon's free
tier and Vercel (spike, D-016) with Groq disabled. With Groq on, cost is one bounded chat
completion per upload (input capped at 12,000 characters). I did not record a dollar figure, so
I would not quote one.

**14. Why local embeddings rather than OpenAI or Voyage?**
Reviewers run `docker compose up` with no keys and fully offline; no network in the write path;
deterministic; small enough for Vercel (D-004). Hosted embeddings may be better quality; the port
makes that a one-adapter change plus `make reindex`.

**15. Where does 0.67 come from? What if a real paraphrase scores below it?**
Measured on the golden passages: the closest match to `quantum chromodynamics` was 0.533, an
unrelated cap table scored 0.637 for `employee shares vesting`, the RSU letter 0.756 (D-036).
0.67 sits between. [TASK-075](evals/075-results.md) requires 0.75 for a semantic hit that adds a new record beside keyword results. It is model- and corpus-specific; the revisit trigger is exactly "held-out
paraphrases fall below the floor". A reranker or a better model are the next levers.

**16. Why can a document never beat a client name or email match?**
Without agreement between keyword and semantic, document scores are capped at 0.4, equal to the
client description tier (D-036). This fixed `vineyard`, where a sale agreement had outranked
Sofia Rossi. With agreement the best document reaches 0.7, still below the substring tier
(0.8), so a memo titled "NevisWealth onboarding memo" cannot list above John Doe for
`NevisWealth` (D-064). An advisor who types a name or email fragment expects the client first.

**17. Why compute summaries synchronously at upload?**
JSON and small file uploads return a searchable document immediately. Large
[file imports](architecture.md#file-imports) return a job id while a worker indexes
passages in batches. Database checkpoints survive interrupted function invocations.
Both paths compute summaries once before publishing a document.

**18. Why no ORM?**
The core of the service is search SQL: tsvector, trigram and pgvector operators, CTEs, custom
aggregates. An ORM would hide or fight it. Three tables did not justify SQLAlchemy and Alembic
(D-013). All SQL is parameterised; no user text is spliced into queries.

**19. What about SQL injection and weird input like `' OR '1'='1`?**
Every value is a bound parameter; LIKE wildcards are escaped; FTS uses `plainto_tsquery` so
operators are plain text. Client matching requires *every* term, so `' OR '1'='1` cannot match
everyone; symbol-only queries return `[]` without a DB call (D-031, D-032, D-033).

**20. Why a 404 for a malformed id instead of 422?**
Either way, no such resource exists (`docs/api.md`, D-028). The routers take ids as plain
strings on purpose so a bad id never becomes a validation error (`web/clients.py`). Deletes accept only
canonical hyphenated UUIDs because Python's UUID parser ignores stray hyphens (D-052).

**21. How does auth work, and what if a key leaks?**
Static `X-API-Key`, compared as SHA-256 digests in constant time, exactly one header, checked once
in one ASGI middleware before the body is read (D-060). Production refuses to start without keys.
Rotation supports two overlapping keys; for a leak, remove the key and redeploy, and check older
deployments that might still accept it (D-040, `docs/deployment.md`). A leaked key is also bounded
by its budget: 60 reads and 30 writes per minute, plus the 500-document cap (D-099, D-070). It
is a reviewer credential, not user auth.

**22. Cold starts?**
Observed 7.6 s for a first semantic search after idle, 0.125 s on repeat (TASK-024). Causes: a
new worker loading the model and Neon resuming. Mitigations: warm-up ping, Neon minimum compute,
or a container host where the model stays loaded (D-041 revisit).

**23. Why Groq `gpt-oss-20b`?**
Owner preference for an open model on fast hosted inference (D-007). The held-out benchmark
compared 20B and 120B with two prompts: both kept all required facts; 120B showed no advantage on
these rules and had higher p95 latency, so 20B stayed (`docs/evals/2026-12-12-holdout.md`).

**24. What if the embedding model fails?**
Vectors are validated; failure raises `EmbeddingUnavailable`. Document creation answers `503`
and stores nothing, because a document without vectors would never be found by meaning. Search
answers `200` from names, emails and keywords (the concept map still finds the utility bill for
`address proof`), sets `X-Search-Degraded: semantic` and logs the outage without the query
(D-065). Client-only search never calls the model.

**25. Why not use an LLM at query time to rewrite the query?**
Latency and a key on every search, and non-deterministic ranking (D-005). The concept map gives
the same benefit for the known vocabulary, offline and explainably.

**26. What would you do with more time?**
In order: an independently labelled query set with nDCG; multi-tenancy with real auth and RLS;
bulk ingest, a cross-encoder reranker on the top 20; observability
without PII; plural-tolerant concept triggers; offline LLM-assisted growth of the concept map.
See section 11. (Per-key rate limits and a first held-out set are done: D-069, D-072.)

**27. What would you cut if you had half the time?**
The plan named the order: LLM enrichment tags first, then the Groq summary (keep extractive),
then deployment (keep Compose) (`docs/SCOPE.md` time budget). I would keep the concept map, the
hybrid channel and the eval harness, because they are what satisfy and prove the brief.

**28. How did you use AI coding agents without losing quality?**
Agents worked one task per PR under explicit rules in `AGENTS.md`: failing test first, fakes for
every external service, typed models only, green gate in Docker, a `Verified:` block per layer,
and a decision log entry for every real choice. The development history records what each task
verified (`docs/development-history.md`).

**29. Multilingual clients?**
Out of scope; English FTS and an English model (D-021). Path: `simple` FTS config plus a
multilingual embedding model; accents are already folded for names. The benchmark (question 31)
measured the model half: today Spanish, French, German and Romanian queries reach the English
documents with MRR 0.32; int8 `multilingual-e5-small` gets 0.63 in the same 384 column. The
switch criteria per language are in question 34.

**30. Why are delete endpoints there if the brief did not ask for them?**
The shared demo needed a way to clean up sample data, and permanent delete with cascade is simpler
and safer than a soft delete that every search channel must filter (D-052).


**31. Is bge-small really the best embedding model? Did you compare multilingual ones?**
Measured, not assumed (TASK-049, D-073, [report](evals/2026-12-12-embeddings.md)).
`make eval-embeddings` ran 21 configurations of 19 open models (fastembed's list up to base size, plus
four multilingual ones) through the real pipeline, each on fresh databases with its own vector
size, its documented prefixes and its own floor swept on the golden set. Held-out and a new
multilingual set (es/fr/de/ro queries over the golden documents) were never tuned on.
- **Keep bge-small for English.** 18/18 golden, held-out MRR 0.84, 67 MB, 2.5 ms per query. No
  English model that fits Vercel beat it by the two-query bar. `gte-base` gains 0.10 held-out MRR
  but does not fit the 500 MB bundle and lets 3 multilingual negatives through. Bigger is not
  better here, because the concept map and FTS do most of the work and the vectors only add
  agreement (D-036).
- **If multilingual becomes a requirement:** int8 `multilingual-e5-small` (custom-registered,
  334 MB bundle, still 384 dimensions, floor ~0.80) doubles multilingual MRR (0.32 → 0.63) and
  holds golden 18/18. The costs: a one-point floor, `vineyard` losing client top-1, and the
  English-only FTS still needing a `simple` configuration. `multilingual-e5-large` is best (0.66)
  but 2.25 GB, too big for Vercel.
- Same numbers at the production floor 0.67 show why the floor is per model: most other models
  lose a golden query or let `quantum chromodynamics` through at 0.67.

**32. How do you stop one reviewer from exhausting the shared demo?**
Each key has a read budget (60 a minute) and a write budget (30 a minute), counted with one upsert
per request in a Postgres table, so the count holds across serverless instances without a Redis.
Over budget is a `429` with `Retry-After`, before the route runs. The workspace stops accepting
uploads at 500 documents with a `409`, checked before any model work (D-099, D-070). Fixed windows
allow up to twice the budget across one boundary.

**33. What did the pre-submission audit change?**
PRD 006: one-letter queries no longer return every client (word starts, D-061); a SQL bug is a
`500`, not a retryable `503` (D-058); eval tooling moved out of the runtime package (D-059); one
auth middleware (D-060) and one search cursor (D-062); search Fakes are scripted and matching is
tested only in Postgres (D-063); documents can no longer outrank identifier matches (D-064);
search survives a model outage (D-065); channels run at once (D-066); the brief's field shapes
(D-068); rate limits (D-099, D-070); faster ingest (D-071); concept-map gaps (D-072); an
embedding benchmark (D-073).

**34. Which languages does search support, and when would you switch to a multilingual model?**
English only, on purpose (D-079): the seed data, the brief and the demo are English, and
`bge-small` is best there. The trigger is clients or documents in another language. Then int8
`multilingual-e5-small` (same 384 column, fits Vercel, about 2× the memory) lifts multilingual MRR
per language: Spanish 0.17 → 0.81, French 0.20 → 0.65, Romanian 0.33 → 0.58, German 0.33 → 0.50
(its weakest; re-benchmark `paraphrase-multilingual-MiniLM` if German dominates). English queries
over foreign documents stay at 0.60. A model switch does not fix the keyword half: FTS uses the
`english` configuration and the concept map is English, so each language needs its own FTS
configuration (`spanish`, `french`, `german`, `simple` for Romanian, which Postgres lacks) and
translated triggers. Chinese, Japanese, Korean and Arabic were not measured and need their own
eval. Steps: re-run the benchmark (it predates the D-064 ceiling), floor 0.80, register the model,
`make reindex`.

**35. Which models did you test, and how good is search on queries you never tuned on?**
Every model and how it was scored is on one page: [Models tested](models.md). 21 embedding
configurations, two Groq models and two prompts, the extractive fallback, and Opus 5.5 as an
advisory judge. On v0.4.0 the three query sets give golden 18/18, held-out 15/17 and a new
extended set, written before measuring, 33/40 (TASK-050). Opus 5.5 agreed with all nine failures
and found 16 passing queries where our labels were too lenient
([Opus report](evals/2026-12-12-judge-opus.md)). TASK-053 through TASK-055 addressed those failures. All four sets are
now regression checks. They use the same small corpus of fictional documents.

---

## 11. Limitations and roadmap

### Known limitations and weak spots (be upfront)

| Area | Limitation | Source |
|---|---|---|
| Evaluation | 18 golden queries on 18 documents informed tuning; 17 held-out (15 pass) and 40 extended queries (33 pass) over the same documents were never tuned on. No precision labels; Opus found 16 lenient passes | D-036, D-072, `docs/evals/README.md` |
| Access control | One shared workspace; every key can read, write and delete everything; no per-user audit | ADR 0006, D-052 |
| Abuse protection | Per-key request budgets only (D-069); pool limits per process (10 connections, 140 waiting borrowers, then 503) | `db/pool.py`, D-051, D-066 |
| Cold starts | First semantic search after idle took 7.606 s | `docs/development-history.md` |
| Keyword relevance | `ts_rank`, not BM25; no field-length normalisation | spike |
| Concept map | 12 hand-curated English groups. Unlisted phrasing may miss. Exact owner names filter both document channels. | D-084, D-085 |
| Semantic floor | 0.67, rising to 0.75 for additional documents alongside keyword hits | D-036, D-109 |
| Long documents | can fill several of the 120 nearest-passage slots | ADR 0001, ADR 0009 |
| Search paging | at most 200 hits for any `type`; any write that changes the window invalidates cursors (422) | ADR 0009, D-062 |
| Latency path | the client, keyword and semantic channels run at once (D-066), and repeated queries can reuse the BGE vector | `search/service.py`, `docs/evals/2026-12-12-search-pages.md` |
| Summaries | Explicit English corrections can discard useful context. Groq input is capped at 12,000 characters. | [Fact checks](evals/058-summaries.md), ADR 0003 |
| LLM tags | can change rankings (pension statement entered `address proof` with tags) | `docs/evals/2026-12-12-search-tags.md` |
| Ingest | JSON creation includes up to 5 s of Groq or 30 s of Qwen alongside embedding; no bulk endpoint | D-008, D-053 |
| Short client queries | one- or two-character terms cannot use trigram indexes; on 20k synthetic clients `q=a` took 74 ms after word-start matching (226 ms before) | D-061 |
| Idle connections | the pool does not check a connection on checkout, so the first request after Neon drops an idle one can get a `503` | `docs/design-notes.md`, `.agents/refactor-backlog.md` |
| Contract | `client_id` path name vs sketch (client field shapes match since D-068) | `docs/requirements-review.md`, D-057, D-068 |
| Scope | no update endpoints, no OCR, English only | `docs/SCOPE.md`, D-079 |

### Optimization roadmap

**Quick wins (hours)**

1. Done in TASK-045 (D-066): the client, keyword and semantic channels run concurrently in a
   `TaskGroup`; at 5k clients and 20k documents mixed p50 went from about 34 to 13 ms locally.
2. Done in TASK-070. The [bounded cache](architecture.md#what-runs-on-each-search)
   reuses recent vectors for paging while the database supplies current results.
3. `type=client` already skips the model. Consider also skipping the semantic channel for mixed
   queries that are clearly identifiers (an email, or an exact name hit), but measure with
   `make eval` first.
4. Warm-up: a scheduled `/health` plus one search, and Neon minimum compute during review windows.
5. A request timeout budget for search (per-key rate limits are done, D-069).
6. Check pooled connections on checkout, or measure a short `max_idle` (refactor backlog).
7. Grow the held-out set with queries written by someone else; add more no-match queries to
   estimate false positives.

**Medium (days)**

1. Multi-tenancy: `advisor_id`, OIDC identities, repository filters plus row-level security, audit
   log of reads and deletes.
2. TASK-071 added queued file imports. Bulk import of multiple files is still a possible extension.
3. Cross-encoder reranker on the fused top 20, gated by eval gains and latency.
4. Graded relevance and nDCG in the eval; track the summary fallback rate and tag precision.
5. Concept map growth: generate candidate phrases offline with an LLM, review them in, bump
   `CONCEPT_MAP_VERSION`, run `make eval` (D-005).
6. Diversity in the semantic pool: cap passages per document before the 120-slot cut.
7. Observability: per-route latency and error metrics without query strings (D-043 revisit).

**Bigger changes (weeks, triggered by evidence)**

1. Keyword channel on BM25 (OpenSearch adapter, or a Postgres BM25 extension) when relevance or
   scale requires it (D-024 triggers).
2. Learning to rank from advisor click and feedback signals.
3. Multilingual: `simple` FTS config plus a multilingual embedding model (D-021).
4. OCR and per-page chunking for scanned files.
5. Container hosting or provisioned compute to remove cold starts if a latency objective is set.

---

## 12. Glossary

| Term | Plain explanation |
|---|---|
| **Advisor / client / document** | The advisor is the user. A client is a person the advisor serves. A document belongs to one client. |
| **Lexical / keyword search** | Finding text that contains the same words as the query. |
| **Semantic search** | Finding text with a similar *meaning*, even with different words, by comparing embeddings. |
| **Hybrid search** | Running keyword and semantic search together and combining the results. |
| **Embedding** | A list of numbers (here 384) that represents the meaning of a piece of text. Similar meanings give nearby lists. |
| **Cosine similarity** | A score from about -1 to 1 for how closely two embeddings point in the same direction. 1 means same direction. Here, results below 0.67 are dropped. |
| **Chunk / passage** | A slice of a long document (200 words, overlapping by 40) embedded on its own, because the model reads limited text at once. |
| **bge-small** | The small open embedding model used here (`BAAI/bge-small-en-v1.5`), run locally with ONNX. |
| **ONNX** | A portable format for running machine-learning models without the original training framework. |
| **pgvector** | A Postgres extension that stores embeddings and finds the nearest ones. |
| **HNSW** | "Hierarchical Navigable Small World": an index that finds approximately nearest vectors fast by hopping through a layered graph, instead of comparing against every vector. |
| **FTS (full-text search)** | Postgres's built-in keyword search with stemming and stop words. |
| **tsvector** | Postgres's stored, searchable form of a text: normalised words with positions and weights. |
| **tsquery** | Postgres's form of a search query (words joined by AND, OR, phrase operators). |
| **Stemming** | Reducing words to a root so `tables` matches `table`. |
| **Stop words** | Very common words (the, of, and) ignored by search. |
| **ts_rank** | Postgres's relevance score for how well a tsvector matches a tsquery. |
| **ts_headline** | Postgres function that cuts a snippet and wraps matched words in `<mark>` tags. |
| **Weights A / B / C** | Field importance in the search vector: title A (highest), tags B, content C. |
| **Trigram** | A sequence of three characters. `john` has trigrams like `joh`, `ohn`. Comparing shared trigrams measures how alike two strings are, which tolerates typos. |
| **pg_trgm** | Postgres extension for trigram similarity and fast substring search. |
| **unaccent** | Postgres extension that strips accents, so `García` matches `garcia`. |
| **GIN index** | "Generalized Inverted Index": like a book's index, maps each word or trigram to the rows containing it. Used for FTS and trigram search. |
| **Generated column** | A column Postgres computes from other columns on every write, so search fields never go stale. |
| **Concept map** | Our curated list linking purposes (proof of address) to the document types that serve them (utility bill). |
| **Query expansion** | Adding related phrases to a search; here, evidence phrases from the concept map. |
| **RRF (reciprocal rank fusion)** | A way to merge ranked lists: each list gives an item `1/(60 + its position)`, and the totals decide the final order. Uses positions only, so the lists don't need comparable scores. |
| **Recall@5** | Of the documents that should be found, the share that appear in the top 5. |
| **MRR (mean reciprocal rank)** | Average of 1 / (position of the first correct result). First place = 1.0, second = 0.5. |
| **Top-1 accuracy** | Share of queries where the very first result is correct. |
| **nDCG** | A ranking metric that uses graded relevance (very / somewhat / not relevant) and rewards good results near the top. Not used yet; a planned next step. |
| **Golden set** | A fixed list of queries with known correct answers, used to measure search quality repeatably. |
| **Word start** | A query word must begin a word of the name or email (`ann` → Ann, not Joanna) to score 0.8. |
| **Degraded search** | Search answered from names, emails and keywords while the embedding model is down; marked by `X-Search-Degraded: semantic`. |
| **Rate limit / budget** | The number of requests a key may send per clock window (60 reads and 30 writes per minute); over it, `429`. |
| **Held-out set** | Test examples not used for tuning, which give a fairer estimate of real performance. |
| **Cross-encoder / reranker** | A model that reads the query and a candidate together and rescores it; more accurate than embeddings but slower. Not used yet. |
| **BM25** | The standard keyword relevance formula used by Elasticsearch, accounting for word rarity and document length. |
| **Keyset pagination** | Paging by "give me items after this last key" rather than "skip N rows"; stable when new rows are inserted. |
| **Cursor** | An opaque token returned in `X-Next-Cursor` that you send back to get the next page. |
| **Port / adapter / fake** | An interface, a real implementation of it, and a test implementation of it. |
| **Composition root** | The single place (`factory.py`) where the app's parts are wired together. |
| **RFC 9457 problem+json** | A standard JSON shape for HTTP errors: `type`, `title`, `status`, `detail`. |
| **Extractive summary** | A summary made by copying selected sentences, with no model. |
| **Groq** | A hosted inference provider; here it runs the open model `openai/gpt-oss-20b`. |
| **Prompt injection** | Text inside a document that tries to give the LLM new instructions. |
| **Cold start** | Extra delay when a serverless worker or a scaled-to-zero database starts from idle. |
| **Neon** | Managed serverless Postgres, here with pgvector and pg_trgm. |
| **Vercel** | Serverless hosting platform; the API runs as a Python function. |
| **ADR** | Architecture Decision Record: a short document for one significant decision. |
| **PRD** | Product Requirements Document: the plan for a feature area, sliced into tasks. |
