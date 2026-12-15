# Decision log

Every product/technical decision and recommendation, **why** we made it, and **when to revisit**
it. Reviewers grade trade-offs, so this file is the "why" index; big, cross-cutting decisions also
get an ADR in [`adr/`](adr/) when they ship (`/archive`).

**Rules (agents and humans):**
- Add an entry whenever you choose between real alternatives (library, data model, API shape,
  ranking, error semantics, infra). Small local choices go in `design-notes.md` instead.
- Never edit history: to change a decision, add a new entry and mark the old one
  `superseded by D-NNN`.
- `Source` says who decided: **user** (confirmed by the project owner), **rec** (recommendation
  by the agent, accepted by default — challenge freely), **spike** (backed by measured evidence).
- `Revisit if` is the concrete trigger that would make us reopen it.

| Status | Meaning |
|---|---|
| accepted | in force |
| proposed | planned, not yet confirmed by implementation |
| superseded | replaced — follow the link |

---

### D-001 Python 3.12 + FastAPI + uv/ruff/ty/pytest
- Date: 2026-12-10 · Status: accepted · Source: user (Python) + rec (FastAPI)
- Decision: Python 3.12, FastAPI (async, Pydantic v2), uv toolchain, ruff, ty, pytest.
- Why: brief allows Java/Kotlin or Python; owner prefers Python. FastAPI gives OpenAPI/Swagger
  docs for free (a deliverable), typed request validation (proper 422s) and async I/O.
- Alternatives: Flask (no typed validation / OpenAPI built in), Django REST (heavy for 3 endpoints),
  Litestar (less familiar to reviewers).
- Revisit if: never for this assignment.

### D-002 Postgres 17 + pgvector + pg_trgm as the only store and search engine
- Date: 2026-12-11 · Status: accepted · Source: user
- Decision: one Postgres holds clients, documents, chunks and vectors; search uses built-in
  full-text search (`tsvector`), `pg_trgm` (fuzzy/substring) and `pgvector` (HNSW, cosine).
- Why: one container in docker-compose, real transactional store, every search primitive we need
  in one place, and a managed equivalent exists for deploy (Neon supports pgvector + pg_trgm).
- Alternatives: OpenSearch/Elasticsearch (better BM25/relevance tooling but a JVM service, ~1–2 GB
  RAM, dual-write or ES-as-primary-store); in-memory/SQLite (simplest but weak production story,
  no concurrent writers, restart loses data).
- Revisit if: corpus grows past a few million chunks or relevance tuning needs BM25F/learning to
  rank → OpenSearch. Re-checked against ES/OpenSearch on 2026-12-11 → kept (D-024).

### D-003 Hybrid search: lexical + semantic channels fused with RRF
- Date: 2026-12-11 · Status: proposed · Source: spike ([2026-12-11 embedding spike](spikes/2026-12-11-embedding-models.md))
- Decision: documents are retrieved by two channels — lexical (FTS over title + content + enrichment
  tags, query expanded with the concept map, D-005) and semantic (pgvector over chunk embeddings) —
  and fused with Reciprocal Rank Fusion (k = 60), with a relevance floor so unrelated documents are
  not returned just because a vector search always returns *something*.
- Why: the spike showed vectors alone don't satisfy the brief's own example (`address proof` →
  `utility bill`); lexical alone misses paraphrases. RRF needs no score calibration between
  channels, is ~10 lines of pure Python and is easy to unit test.
- Alternatives: vectors only (fails the example); lexical only (no "similar terms"); weighted score
  sum (needs per-channel calibration); cross-encoder re-ranker (more model weight, latency).
- Revisit if: the golden-set eval (D-015) shows a channel consistently hurting MRR, or a re-ranker
  becomes affordable.

### D-004 Embeddings: local fastembed `BAAI/bge-small-en-v1.5` (384-d, quantized ONNX)
- Date: 2026-12-11 · Status: proposed · Source: user (local ONNX) + spike (model)
- Decision: embed with fastembed's quantized bge-small (67 MB) in-process, behind an `Embedder`
  port with a deterministic Fake for unit tests.
- Why: no API key needed → reviewers run `docker compose up` offline; deterministic; small enough
  to consider for Vercel. In the spike it was the best of 8 cheap models for the target query;
  bigger models were not better.
- Alternatives: hosted embeddings (OpenAI/Voyage/Jina — better quality, but keys for reviewers and
  network in the write path; Groq has no embeddings endpoint); bge-base/gte-base/arctic-m (3–6×
  bigger, not better on the target case).
- Revisit if: the golden eval stalls below target on paraphrase queries, or the Vercel bundle limit
  (D-016) forces a remote embedder.

### D-005 Curated wealth/KYC concept map for query expansion
- Date: 2026-12-11 · Status: proposed · Source: spike + rec
- Decision: a small, versioned, code-reviewed concept map (e.g. *proof of address* → utility bill,
  bank statement, lease/tenancy agreement, council tax bill; *proof of identity* → passport, ID
  card, driver's licence; *proof of income*, *source of funds/wealth*, *risk profile*…) expands the
  lexical query. Expansion is visible in the response (`matched_terms`).
- Why: the advisor domain has a finite, high-value compliance vocabulary that general embeddings do
  not know (spike). Deterministic, offline, unit-testable, explainable to an advisor.
- Alternatives: LLM query expansion at search time (latency + key on every search, non-deterministic);
  relying on embeddings (fails); WordNet-style generic synonyms (wrong domain).
- Revisit if: maintaining the map becomes a bottleneck → generate candidates with an LLM offline and
  review them into the map.

### D-006 Client search: substring + trigram similarity + description FTS
- Date: 2026-12-11 · Status: accepted (implemented and refined by D-032) · Source: rec
- Decision: clients match on case-insensitive substring and `pg_trgm` word similarity over
  first/last/full name and email (also split into local part and domain, so `NevisWealth` hits
  `neviswealth.com`), plus FTS over description. Score order: exact email/name > prefix/substring >
  fuzzy (typos) > description.
- Why: client lookups are mostly names, emails and company names, where character-level matching
  beats semantics; trigram handles typos (`Jon Doe`). No embeddings needed for clients.
- Alternatives: embed client profiles (overkill, fuzzy for exact identifiers); plain `ILIKE` only
  (no typo tolerance, no ranking).
- Revisit if: descriptions become long free text where semantic matching matters.

### D-007 Summaries: Groq-hosted open model (`openai/gpt-oss-20b`) + extractive fallback
- Date: 2026-12-11 · Status: proposed · Source: user (Groq, open model) + rec (fallback, model size)
- Decision: a `Summarizer` port with a Groq adapter (OpenAI-compatible chat completions, JSON
  output validated by Pydantic) defaulting to `openai/gpt-oss-20b`, model configurable; an
  extractive adapter (lead sentences) when no key is set or Groq fails.
- Why: owner wants an open-source model on Groq — fast and cheap. The fallback keeps
  docker-compose fully working offline for reviewers and keeps document creation reliable.
- Alternatives: Claude/OpenAI (closed models; owner preference); local Ollama (heavy for reviewers'
  machines and for Vercel); no summary (it's optional, but cheap to add behind a port).
- Revisit if: summary quality is poor on long documents → `gpt-oss-120b`, or map-reduce over chunks.

### D-008 Summary + enrichment computed at ingest, synchronously, with a timeout
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: `POST /clients/{id}/documents` calls the summarizer (≤ ~5 s timeout) once and stores
  `summary`, `summary_source` (`llm` | `extractive`) and enrichment tags with the document; failure
  degrades to extractive, never to a failed upload.
- Why: on Vercel serverless, background work after the response is not reliable; summaries are then
  free at read/search time and can feed search (D-009).
- Alternatives: on-demand `GET /documents/{id}/summary` with caching (first read slow, cache logic);
  a queue + worker (infra beyond the brief).
- Revisit if: ingest latency matters (bulk uploads) → background job/queue.

### D-009 Optional LLM enrichment tags feed the lexical channel
- Date: 2026-12-11 · Status: proposed · Source: spike + rec
- Decision: the same LLM call returns `doc_type` and `purposes` (e.g. *utility bill*, *proof of
  address*) that are indexed with the document's FTS vector (lower weight than title).
- Why: generalises beyond the hand-curated map (D-005) for unseen document types; cheap since the
  call already happens for the summary.
- Alternatives: none needed for the brief; this is a quality boost measured by the eval.
- Revisit if: the eval shows no gain → drop it to keep ingest simple.

### D-010 `/search` response: top-level array of typed hits
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: keep the brief's contract (`200` → JSON array) and make each item
  `{type: "client"|"document", score, matched_fields, matched_terms, highlight?, client|document}`.
  Query params: `q` (required, trimmed, 1–200 chars), `type` (optional filter), `limit` (default
  20, max 100).
- Why: the brief fixes "array of objects" and allows extending models; a discriminated union is
  self-describing in OpenAPI and lets the UI render both kinds; `matched_*` explains *why* a result
  matched (useful to advisors and to reviewers judging relevance).
- Alternatives: envelope `{results, total}` (breaks the brief's array contract); separate
  `/search/clients` and `/search/documents` (the brief asks for one search).
- Revisit if: pagination beyond `limit` is needed → cursor via `Link` header, keep the array body.

### D-011 Cross-type ranking: normalised per-type scores, merged and sorted
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: client and document scores are each normalised to 0–1 and merged into one list sorted
  by score (ties: clients first); `type=` filters.
- Why: simple and predictable; an advisor typing a name expects the client first.
- Alternatives: fixed sections (clients then documents); RRF across types (ranks are not comparable
  across different channels' candidate pools).
- Revisit if: the golden set shows documents buried under weak client matches.

### D-012 Errors: RFC 9457 problem+json; 404 / 409 / 422 semantics
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: all errors use `application/problem+json` (`type, title, status, detail, errors[]`);
  `422` invalid body/query, `404` unknown client/document, `409` duplicate client email
  (case-insensitive unique), `401` missing/invalid API key when auth is on, `503` database down.
  No stack traces in responses.
- Why: "proper HTTP codes" is an explicit requirement; one stable error shape is easy to test and
  document.
- Alternatives: FastAPI's default `{detail}` (inconsistent shapes between 422 and others).
- Revisit if: the reviewers' platform has a house error format.

### D-013 Data access: psycopg 3 (async) + plain SQL, SQL-file migrations, no ORM
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: repositories write SQL directly with psycopg 3 async + `psycopg_pool`; schema lives in
  ordered `migrations/NNNN_*.sql` files applied by a tiny runner that records them in
  `schema_migrations` (`make migrate`; also run on API start in compose).
- Why: the core of this service *is* search SQL (tsvector, trigram, pgvector operators) which an ORM
  would hide or fight; fewer dependencies; migrations readable by reviewers.
- Alternatives: SQLAlchemy 2 + Alembic (more machinery for 3 tables); SQLModel (same, plus
  coupling of API and DB models).
- Revisit if: the schema grows past ~10 tables or needs autogenerated migrations.

### D-014 Retrieval in SQL, ranking/fusion in pure Python
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: repositories return per-channel candidate lists (id, channel score, matched fields);
  query normalisation, expansion, fusion, thresholds and cross-type merge are pure functions.
- Why: the decision-heavy part (ranking) becomes hermetically unit-testable; SQL stays simple.
- Alternatives: one big SQL ranking query (hard to test and tune).
- Revisit if: candidate pools must be huge (then push more into SQL).

### D-015 Test lanes + golden-set search eval
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: `make test` (hermetic unit: Fakes, in-memory repos, no Docker) · `make test-db`
  (repository + search SQL against a throwaway pgvector Postgres in Docker; CI runs it too) ·
  `make test-integration` (real fastembed model, real Groq when keyed) · `make eval` (golden
  queries in `evals/datasets/search_golden.json` → recall@5 / MRR report in `docs/evals/`).
  The brief's two examples are hard assertions in the db/integration lanes.
- Why: search quality must be measured to iterate quickly and to show reviewers evidence, not
  anecdotes; SQL behaviour can only be trusted against real Postgres.
- Alternatives: testcontainers (extra dep; compose service is enough); SQLite stand-in (different
  SQL dialect, no pgvector).
- Revisit if: CI time > ~5 min.

### D-016 Deploy: Vercel (Python runtime) + Neon Postgres
- Date: 2026-12-11 · Status: proposed · Source: user
- Decision: the FastAPI app runs as a Vercel Python function; Neon provides Postgres with pgvector
  and pg_trgm. Migrations and seed run against Neon from a make target.
- Why: owner's choice; free tiers, quick setup, HTTPS out of the box, same Postgres features as
  local.
- Risk: fastembed + onnxruntime + model ≈ 215 MB; Vercel's Python bundle limit is 500 MB
  (raised from 250 MB; 5 GB "large functions" beta exists) — likely fits, still measured first.
  Cold start loads the model (~1–3 s); Neon Free scales to zero after 5 min idle (extra cold start). Mitigation: TASK-017 measures it first; fallbacks in order: (1) download the
  model to `/tmp` at cold start instead of bundling, (2) slim deps, (3) move only the API container
  to another host (Fly.io/Render) keeping Neon.
- Revisit if: TASK-017 shows the bundle does not fit or cold start > 10 s.

### D-017 Auth for the deployed API: static API key header
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: `X-API-Key` checked against `SEARCH_API_API_KEYS` (comma-separated, compared in
  constant time); disabled when unset (local/compose); `/health` and docs stay open.
- Why: the brief asks for "credentials to the API"; a key is the simplest credential reviewers can
  use from curl/Swagger.
- Alternatives: OAuth2/JWT (no users to log in), Vercel password protection (breaks API clients).
- Revisit if: per-advisor data isolation is needed (multi-tenant) → real auth + row-level security.

### D-018 Document chunking for embeddings
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: content is split into ~200-word chunks with ~40-word overlap (title prepended); each
  chunk gets a vector; a document's semantic score is its best chunk.
- Why: bge-small reads at most 512 tokens; long documents would otherwise be truncated or diluted
  (spike result 2).
- Alternatives: one vector per document (dilution/truncation); sentence-level chunks (noisy).
- Revisit if: eval shows chunk size matters → tune with `make eval`.

### D-019 Assignment PDF not committed
- Date: 2026-12-11 · Status: accepted · Source: rec
- Decision: commit a paraphrase (`docs/assignment/README.md`) and the verbatim API sketch, not the PDF.
- Why: the PDF holds third-party names and email addresses; the repo may become public for review.
- Revisit if: the owner wants the original attached (repo private).

### D-020 Agentic delivery: PRD → tasks → one PR per task
- Date: 2026-12-10 · Status: accepted · Source: user
- Decision: work is planned in `.prds/`, sliced into `.tasks/`, built one task per session/PR with
  TDD and a `Verified:` block (see `AGENTS.md`).
- Why: fast iteration with agents while keeping `main` green and decisions traceable.
- Revisit if: overhead dominates small fixes (allow `chore:`/`docs:` direct commits).

### D-021 English only
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: FTS config `english`, English embedding model.
- Why: brief's examples are English; multilingual models are 3–30× larger.
- Revisit if: advisors' documents are multilingual → `simple` FTS config + multilingual-e5.

### D-022 Identifiers and timestamps
- Date: 2026-12-11 · Status: proposed · Source: rec
- Decision: ids are UUIDv4 rendered as strings (the brief types them as `string`); `created_at` is
  UTC, ISO-8601 with offset; client emails stored lower-cased for uniqueness, returned as given.
- Why: unguessable ids, no ordering leaks; unambiguous timestamps.
- Revisit if: ids must be sortable → UUIDv7.

### D-023 Planning docs committed straight to `main`
- Date: 2026-12-11 · Status: accepted · Source: rec
- Decision: the initial plan (assignment, scope, decision log, PRDs, tasks, datasets) was committed
  to `main` directly; all code from TASK-001 on goes through task branches and PRs.
- Why: docs-only, no code to review against; owner asked to get the base in place quickly.
- Revisit if: n/a.

### D-024 Re-check: keep Postgres over Elasticsearch/OpenSearch (even with Vercel)
- Date: 2026-12-11 · Status: accepted · Source: user asked to re-check + rec · Evidence:
  [search-engine options](spikes/2026-12-11-search-engine-options.md)
- Decision: keep D-002. Borrow ES ideas inside Postgres (synonym map, email tokenisation, RRF,
  `ts_headline`); keep retrieval behind candidate-repository ports so an OpenSearch adapter can
  replace the lexical channel later.
- Why: ES/OpenSearch is better at relevance tooling (BM25, synonym_graph, highlighting), but Vercel
  cannot host it; managed options are paid (Amazon OpenSearch Serverless via Vercel Marketplace,
  Elastic Cloud after a trial) or a tiny sandbox (Bonsai); it still needs Postgres (or loses FK /
  unique-email guarantees) → dual-write, heavy JVM compose for reviewers, +2–4 h in a 10–14 h budget.
- Pros of switching: better lexical relevance and highlighting out of the box; native synonyms;
  strongest story at large scale. Cons: second system + consistency, cost/fragility of deploy,
  reviewer setup weight, more code to test.
- Revisit if: > ~1M chunks or p95 > 300 ms; per-field relevance tuning needed; the company already
  runs Elastic/OpenSearch.

### D-025 Database test lane runs the same `make test-db` locally and in CI
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-001) · Refines: D-015
- Decision: `make test-db` starts a compose `testdb` service (pgvector/pgvector:pg17, port 55433,
  data on tmpfs), runs `tests/db`, and removes the container; the CI `db` job runs that same target
  instead of a GitHub Actions `services: postgres` container. Each test starts from an empty
  `public` schema and applies the real migrations.
- Why: one code path for the lane — the image, port and fixture setup CI checks are exactly the
  ones a developer runs; never touches the dev database on 55432.
- Alternatives: GitHub `services:` Postgres container (second set of settings to keep in sync,
  a CI-only branch in the Makefile); testcontainers (extra dependency).
- Revisit if: CI runners lose Docker Compose, or the lane gets slow enough to want a shared
  database with per-test transactions.

### D-026 Keep FastAPI's strict JSON Content-Type check
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-001)
- Decision: JSON bodies must be sent as `Content-Type: application/json` (`curl --json …` or
  `-H 'Content-Type: application/json'`). A body without a JSON content type gets a `422`
  problem+json; we do not parse form-encoded bodies as JSON.
- Why: `curl -d` defaults to `application/x-www-form-urlencoded`; treating that as JSON would mean
  guessing the format, and FastAPI's strict default also blocks content-type-less cross-site
  requests that skip the CORS preflight.
- Alternatives: `strict_content_type=False` (only covers a *missing* header, so it would not fix
  `curl -d` anyway); sniffing every body as JSON (non-standard, surprises clients).
- Revisit if: reviewers' tooling cannot set a content type.

### D-027 Email checked with `email-validator`, stored as submitted, unique on `lower(email)`
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-002)
- Decision: `email` is trimmed and syntax-checked with the `email-validator` library (no DNS
  lookup), but the submitted spelling is what gets stored and returned — not the library's
  normalised form, which lowercases the domain. Uniqueness is a unique index on `lower(email)`
  (migration `0002`); the in-memory Fake compares `str.lower()` the same way; a clash → `409`.
- Why: the contract says "email returned as submitted"; Pydantic's `EmailStr` would return the
  normalised value. `email-validator` is what Pydantic itself uses, so the rules (one `@`, dotted
  domain, label lengths, ≤ 254 chars, reserved names such as `localhost`) are well-tested instead
  of a home-made regex.
- Alternatives: `EmailStr` (rewrites the address); a regex (misses length/label rules, invites
  arguments about edge cases); `citext` column (one more extension; a `lower()` index does the job).
- Revisit if: addresses must be canonicalised (e.g. for matching against another system).

### D-028 Document content stored verbatim; client existence checked by the service, FK as backstop
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-003)
- Decision: `title` is trimmed then 1–300 chars; `content` must hold non-whitespace and be
  ≤ 100,000 chars, but is stored and returned exactly as submitted (no trim). `DocumentService`
  resolves the client with `ClientService.get` first (malformed or unknown id → `404`); the
  `documents.client_id` foreign key (`ON DELETE CASCADE`) still guards the insert, and the Postgres
  adapter maps a violation of that named constraint to the same `ClientNotFound`.
- Why: content is the advisor's text and the input to search/summaries — leading indentation or
  trailing newlines may matter, and rewriting it silently would surprise. The service check reuses
  the one id-parsing rule from TASK-002 and reads clearly; the FK makes orphans impossible even if a
  client disappears between the check and the insert.
- Alternatives: trim content like names (loses formatting); rely only on the FK (one query fewer,
  but the malformed-id rule would be duplicated in the documents slice); check only in the service
  (orphans possible under a race or a future delete endpoint).
- Revisit if: content needs normalisation for search (do it in the search index, not the stored
  text) or create latency matters enough to drop the extra lookup.

### D-029 `make seed` posts the golden dataset through the API, skipping existing clients by `409`
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-004)
- Decision: `python -m search_api.seed` reads `evals/datasets/search_golden.json` into typed
  models (reusing `ClientCreate`/`DocumentCreate`, so a bad fixture fails before any request) and
  posts every client and its documents to the public API. A `409` on a client means "already
  seeded": the client **and its documents** are skipped, so re-runs create nothing. `make seed`
  runs it in the API's own runtime image (compose profile `seed`, dataset mounted read-only) after
  `make up`, so reviewers need only Docker. Any other status, an unreachable API or a malformed
  `201` body stops the run with `seed failed: <fixture>: <status> <problem title>` and exit 1.
- Why: seeding through the API exercises the real validation, uniqueness and FK paths and keeps
  one write path; the email is the only natural key the API exposes, and a client's documents are
  posted right after it, so "client exists ⇒ its documents exist" holds for every completed run.
- Alternatives: SQL inserts or a DB dump (bypasses validation, ties seed to the schema); a
  `GET /clients?email=` lookup to top up missing documents (new public endpoint only for the seed);
  dedupe documents by title (documents have no natural key); run on the host with `uv run` (needs
  uv; still possible: `uv run python -m search_api.seed`).
- Revisit if: a run can be interrupted mid-client in practice (then add a lookup and top up), or
  the API gets an API key (TASK-018: pass it as a header).

### D-030 OpenAPI document describes the real error contract; examples come from the golden data
- Date: 2026-12-11 · Status: accepted · Source: rec (TASK-004) · Refines: D-012
- Decision: every route declares its error statuses with the exact `Problem` objects the handlers
  send (`web/problems.py` constants), served under `application/problem+json`. `web/openapi.py`
  post-processes FastAPI's generated document through FastAPI's documented `app.openapi` hook:
  error schemas move from `application/json` to `application/problem+json`, and FastAPI's default
  `422 HTTPValidationError` is dropped (it is added even to `GET` routes whose `str` ids cannot
  fail, and its `{detail: [...]}` shape is never sent). Request/response examples are the brief's
  cases (`john_doe`, `jd_utility`), pinned to the golden dataset by a unit test; the document is
  validated as OpenAPI 3.1 in the unit lane (`openapi-spec-validator`, dev only).
- Why: `/docs` is a deliverable reviewers will read; FastAPI's defaults would advertise an error
  shape and statuses the API never returns. Sharing the `Problem` objects means docs and handlers
  cannot drift.
- Alternatives: leave the defaults (wrong docs); a hand-written `openapi.yaml` (drifts from code);
  subclassing `FastAPI` to override `openapi()` (same effect, more surface).
- Revisit if: FastAPI gains per-response media types for `model` responses or a switch for the
  default 422, making the post-processing unnecessary.

### D-031 Client search tracer: whole-query literal substring, symbol-only queries match nothing
- Date: 2026-12-12 · Status: superseded by D-032 (matching rules and scores; query
  normalisation and symbol-only handling still apply) · Source: rec (TASK-006) · Refines: D-006,
  D-010, D-011, D-014
- Decision: the first `/search` slice matches the **whole normalised query** as a literal,
  case-insensitive substring (`ILIKE` with `%`, `_` and `\` escaped, bound as a parameter) of
  first name, last name, full name, email, the email's local part and domain as words
  (`tanaka-family-office.jp` → `tanaka family office jp`) and description. Normalisation: NFKC,
  control characters → spaces, whitespace trimmed and collapsed, then 1–200 characters (else
  `422`). A query with no letter or digit (`@`, `.`, `%`, emoji) returns `[]` without a database
  call. Scores are D-006 tiers in pure Python: name or email `0.8`, description only `0.5` (exact
  matches `1.0` and fuzzy tiers come with TASK-007); ties → newest client; 20 hits max from a
  50-candidate pool. A full-name match counts for both name fields only when neither name alone
  contains the query.
- Why: the tracer must make `NevisWealth` work end to end without overreaching into ranking
  (TASK-007). Whole-query matching never matches "everything" on SQL-ish input (`' OR '1'='1`
  matches nothing), unlike per-word matching where `or` hits most descriptions. Every email
  contains `@` and `.`, so symbol-only queries would match every client. Postgres rejects NUL in
  text, so control characters must go before the query reaches SQL.
- Alternatives: per-word OR matching (noisy on short words, deferred to TASK-007 with tiers);
  `strpos()` instead of escaped `ILIKE` (no escaping needed, but cannot use the trigram GIN
  indexes TASK-007 adds); `422` for symbol-only queries (they are valid text, just unmatchable).
- Revisit if: TASK-007 term-level matching (full name in any order, typos) replaces the
  whole-query rule; or the deploy database's collation folds non-ASCII case differently from
  Python `str.lower()` (local db is `en_US.utf8`; the in-memory Fake lowercases in Python).

### D-032 Client matching tiers: exact > every term > trigram typo > description words
- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-007) · Refines: D-006 · Supersedes:
  D-031 (matching and scores)
- Decision: text is compared **folded** (`search_fold` = `lower(unaccent(x))`, accents first so
  the result does not depend on the database collation). A client's tier is its strongest match:
  **exact** (`1.0`) — the whole query equals the email, the first or last name, or the full name
  in either order; **substring** (`0.8`) — every whitespace-separated query term is a literal
  substring of the first name, last name or email (so `rossi sofia`, `tanaka-family-office`,
  `NevisWealth`); **fuzzy** (`0.5 + 0.2 × similarity`, so 0.5–0.7) — `pg_trgm` `similarity()` ≥
  `0.3` against the full name or the email's words (`Jon Doe` → John Doe 0.55, Jane Doe 0.42);
  **description** (`0.4`) — English full-text search (`plainto_tsquery`: every non-stop word,
  stemmed). Ties → newest; the 50-candidate pool is ordered by tier, similarity, then newest
  before it is capped. `matched_fields` = fields holding a query term (exact/substring), the close
  fields (fuzzy), plus `description` whenever FTS matched. Storage: migration `0004` adds generated
  folded columns (`search_name`, `search_identity` = name + email, `search_email_words`,
  `search_description` tsvector) with GIN indexes (`gin_trgm_ops` ×3, tsvector ×1). The tier
  rules are one pure function (`search/matching.py`) fed by signals that SQL or the Fake measure.
- Why: names and emails are identifiers, so exact beats partial beats typo (PRD 002 story 6);
  term-level AND finds full names in any order without matching "everything" on SQL-ish input
  (`' OR '1'='1` needs all three terms). Plain `similarity()` (Jaccard over word trigrams) is easy
  to reproduce in Python for the Fake (pinned against Postgres in the db lane), unlike
  `word_similarity()`; at 0.3 it keeps `Jon Doe` → John Doe and rejects unrelated names
  (`neviswealth` vs `noah wealthy` = 0.25). Description words via FTS instead of substrings: `vine`
  no longer matches `vineyard`, `vineyards` does. Score bands do not overlap, so the tier order holds
  whatever the similarity. EXPLAIN on 20k synthetic clients + the golden set: every WHERE branch is
  a Bitmap Index Scan (BitmapOr), ~0.1 ms; the same query seq-scans in ~130 ms before the GIN
  pending list is flushed (VACUUM — autovacuum does this in steady state).
- Alternatives: `word_similarity` / `<%` (better for one word inside long text, but its
  extent-based score is hard to mirror in the Fake and noisier on short names); per-term trigram
  matching (`jon` vs `john` = 0.29, below any sane threshold); `prefix` as its own tier above
  substring (no golden query needs it); folding in Python (would not match `unaccent` exactly);
  `ILIKE` substring on descriptions as before (matches inside words, no stemming).
- Revisit if: `make eval` (TASK-009) shows client top-1 < 0.9 or typo recall gaps (tune
  `FUZZY_THRESHOLD` / bands with before/after numbers); many clients share a name so the 50 pool
  truncates exact matches; non-Latin names need case folding beyond the database collation.

### D-033 Document keyword channel: English FTS with accent folding, max-normalised scores, `<mark>` snippets
- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-008) · Refines: D-003 (lexical channel),
  D-010, D-011, D-014
- Decision: documents enter `/search` through English full-text search. Migration `0005` adds a
  text search configuration `search_english` (the `english` stemmer with the `unaccent` filter
  dictionary in front) and a generated `documents.search_tsv` = title (weight A) ‖ content
  (weight C) with a GIN index, so a document is searchable as soon as `POST` returns. The query is
  read by `plainto_tsquery` (every non-stop word required, operators never interpreted). Each
  candidate carries `ts_rank` (A 1.0, C 0.2: title words weigh 5× content words), the fields that
  hold any query term (`ts_filter` per weight `@@ ANY` of one tsquery per term), `left(content,
  300)` as `content_preview` (never the full content), and a `ts_headline` snippet (≤ 2 fragments
  of ≤ 35 words, cut from `title — content`, matched words in `<mark>…</mark>`). The pool is the
  top 50 by rank, then newest; `ts_headline` runs only on that pool. In the ranker, a document's
  score is its rank divided by the best rank in the pool (best document = `1.0`); clients keep
  their D-032 tiers; the merge sorts by score, ties → clients first, then newest; `type=` skips the
  other channel entirely; `limit` 1–100 (default 20) caps the merged list. The response is a
  discriminated union on `type` (`ClientHit | DocumentHit`), with `type` required in the schema.
- Why: FTS gives stemming (`tables` → table), stop words and per-field weights out of the box, and
  is indexable; a text search configuration instead of `search_fold()` on the column lets
  `ts_headline` (which re-parses the original text) mark `María` for `maria`. Max-normalising is the
  simplest per-type normalisation (D-011) that keeps the best document level with an exact client
  match, so `Rossi` lists Sofia Rossi (`1.0`, client first on the tie) then her documents, while a
  description-only client (`0.4`) sits below the best document for `estate planning`. The snippet
  is plain text with `<mark>` tags rather than escaped HTML: the API returns data, not markup;
  clients rendering it as HTML must escape the text and re-insert the tags (documented on the
  field). Odd input stays words: `' OR '1'='1` becomes the word `1` (2 of 18 golden documents),
  never "everything".
- Alternatives: `ts_rank_cd` (cover density; needs positions of every term close together —
  little gain on short queries); `websearch_to_tsquery` (quotes and `-` become syntax: OR/NOT from
  untrusted input); `search_fold()` + plain `english` (snippets could not mark accented words);
  `ts_rank` normalisation flag 32 as an absolute 0–1 score (puts nearly every document below the
  client description tier: documents buried); per-type score bands as for clients (would need a
  second tier table before the eval baseline exists); a snippet from the content only (missed the
  title's exact `cap table`); returning offsets instead of markup (heavier for every client).
- Revisit if: `make eval` (TASK-009) shows weak documents above strong clients (e.g. a
  content-only match outranking a `0.8` client) — then cap or band document scores; the semantic
  channel (TASK-011) replaces the raw rank with fused RRF scores (same max-normalisation applies);
  documents grow large enough that `ts_headline` on a 50-pool dominates latency (cut it to the
  merged top `limit`).

### D-034 Search eval: golden queries through the in-process API over a fresh Postgres, ranks in the mixed list
- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-009) · Refines: D-015
- Decision: `make eval` recreates a throwaway Postgres (compose `evaldb`, tmpfs, port 55434),
  then `python -m search_api.evals --database-url …` migrates it, seeds the golden dataset through
  the API and runs every golden query through `GET /search?limit=100`, all in process (httpx ASGI
  transport over `build_app` with the real Postgres adapters). Hits map back to fixture keys by
  the ids the seed returned. Each query is scored on the **one mixed list** an advisor sees
  (clients and documents together, no `type`). Metrics: per query, the relevant set is the union
  of keys its expectations name; recall@5 = share of that set in the first 5 results; reciprocal
  rank = 1 / rank of the first relevant result (0 if none). Document recall@5 averages document
  queries, MRR averages every query with expected keys (client, document and mixed), client top-1
  = share of client queries whose first result is an expected client. Expectation checks:
  `expect_top` = the first n results are exactly the n keys, `expect_any_top3/5` = one key within
  k, `expect_top3_include` = every key within 3, `expect_empty` = no results. The report pair
  `docs/evals/<date>-search.{md,json}` puts the `docs/SCOPE.md` targets first, then every query
  (rank of each expected key, top results) and the failing expectations. The CLI requires
  `--database-url` and refuses a database that already holds golden clients rather than wiping
  it. Baseline (lexical only): document recall@5 0.17, MRR 0.56, client top-1 0.86, 11/18 pass —
  the 7 failures are the concept and paraphrase document queries, as D-003 predicted (lexical
  alone cannot link `address proof` to `utility bill`).
- Why: the mixed list is what the brief's examples and the user see, so it also catches the PRD's
  "documents buried under clients" risk (and the reverse: `vineyard` lists a vineyard-sale
  document above Sofia Rossi). Going through the API exercises validation, ranking and the merge
  exactly as served, without a running stack or a port; a fresh tmpfs database makes every run
  start from the same rows. Refusing a non-empty database keeps the eval from silently scoring
  against seeded-earlier ids or ever touching dev data.
- Alternatives: calling `SearchService` directly (needs a second composition root; skips the
  route); HTTP against `make up` (depends on the dev volume's contents); per-type ranks (hides
  cross-type burial); hit@k instead of recall (a query with four valid address proofs would score
  1.0 on any one); dropping the schema first (destructive if pointed at the wrong URL).
- Revisit if: the golden set grows past ~200 queries (run queries concurrently); the deployed API
  needs evaluating (add `--api-url` mode with a pre-seeded key map); graded relevance matters
  (nDCG with grades in the dataset).

### D-035 Concept-map expansion: directional phrase groups, context kept, summed evidence at half weight
- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-010) · Refines: D-005, D-033
- Decision: `search/concept_map.py` holds 6 versioned concept groups (`CONCEPT_MAP_VERSION
  2026-12-12.1`: proof of address, proof of identity, proof of income, source of wealth, risk
  profile, estate planning). Each lists purpose phrases (triggers) and evidence phrases.
  `expand(q)` (pure) finds triggers as whole words in order, ignoring case, accents and
  punctuation; each matched concept yields its evidence phrases (each once, never a matched
  trigger itself) with the query words outside the triggers as **context**. Expansion is
  **directional**: evidence (`utility bill`) never expands back to its purpose. The document
  channel takes `expansions` on its port; a document matches an expansion when it holds the
  phrase as adjacent words (`phraseto_tsquery`) **and** every context word (`plainto_tsquery`).
  Rank = `ts_rank(query)` (when the query matches) + `EXPANSION_WEIGHT` (0.5) × Σ `ts_rank` of
  each matched expansion. Candidates report `matched_terms` = the query (only when its own words
  matched) followed by the evidence phrases that matched; fields and the `<mark>` snippet cover
  both. Migration `0006` adds `tsquery_or_agg` (an aggregate over `tsquery_or`, the `||`
  operator) so the expansions are one OR-ed tsquery and the pool filter stays
  `search_tsv @@ query OR search_tsv @@ evidence` — a BitmapOr of two GIN scans (0.15 ms on 20k
  documents); `@@ ANY(array)` cannot use a GIN index.
- Why: brief example and the compliance queries need domain knowledge no general model has
  (D-005). Context keeps a narrowed query narrow (`proof of income 2023` → only the 2023 tax
  return; `Rossi address proof` → nothing instead of everyone's bills), with the same
  every-word rule as the keyword channel. Summing per-phrase ranks makes more evidence rank
  higher; `ts_rank` of the single OR-ed query does not (it averages over all 11 address phrases,
  so `Water and gas invoice` beat the electricity bill matching two phrases) — a contract test
  pins it. Half weight keeps a document matching the query's own words above one matching only
  the expansion in the same field. Reporting the query only when it matched keeps
  `matched_terms` honest (`address proof` is not in the utility bill).
- Evidence: [`docs/evals/2026-12-12-search-concept-map.md`](evals/2026-12-12-search-concept-map.md)
  vs the baseline: document recall@5 0.17 → 0.89, MRR 0.56 → 0.91, client top-1 0.86 → 0.86,
  11 → 17 of 18 queries pass. Only the paraphrase `employee shares vesting` still fails (TASK-011).
- Alternatives: drop the context and search evidence phrases alone (every client's bills for
  `John address proof`); evidence words as a bag, not a phrase (`bill … utility` matches);
  bidirectional synonyms (`utility bill` would return every proof of address); expansions OR-ed
  into `plainto_tsquery` text (user text and map text mixed in one string); stemming triggers
  (plural purposes are listed explicitly instead — the map is small); one `ts_rank` over the OR-ed
  evidence (see above); the report under the default name (would overwrite the committed
  same-day baseline, so it is saved as `2026-12-12-search-concept-map.*`).
- Revisit if: filler words next to a purpose (`address proof documents`) are common in real
  queries → drop or stop-list context words when the semantic channel (TASK-011) already covers
  them; the map outgrows a code review → generate candidates offline with an LLM and review them
  in (D-005); RRF (TASK-011) replaces max-normalised scores → re-check `EXPANSION_WEIGHT` on the
  eval.

### D-036 Hybrid document retrieval and cross-type scores
- Date: 2026-12-12 · Status: accepted · TASK-011 · Refines D-003, D-004, D-011, D-014, D-018,
  D-033 and D-035. · The top score with agreement (1.0) is superseded by D-064 (0.7).
- Decision: embed the query and title-prefixed 200-word passages (40-word overlap) with local
  fastembed `BAAI/bge-small-en-v1.5`. Postgres selects up to 50 nearest passages by cosine
  distance, keeping the best per document. Python drops semantic similarities below **0.67**.
  For a purpose with extra context, only lexical matches remain eligible. The lexical channel
  retains expansion weight 0.5. Each channel contributes `1 / (60 + position)` with positions
  starting at 1 and equal ranks sharing a position. Divide by the best fused score. If no
  document has both kinds of evidence, scale all document scores to a maximum of **0.4**,
  the description tier. Lexical evidence supplies the snippet when available.
- Why: on the golden passages the closest match to `quantum chromodynamics` scored 0.533,
  and an unrelated cap table scored 0.637 for `employee shares vesting`. The RSU letter
  scored 0.756. The floor keeps that letter and leaves the weaker purpose associations to
  the curated phrases. Without the context check, `proof of income 2023` also returned a
  pension statement and a driving licence. Unconditional normalisation to 1.0 left Sofia
  second for `vineyard`. The new maximum ties the sale agreement with her description and
  the existing client-first tie break puts her first. It also moves `source of wealth`'s
  certificate to second behind her description.
- Evidence: [concept map](evals/2026-12-12-search-concept-map.md) →
  [hybrid](evals/2026-12-12-search-hybrid.md), recall@5 0.89 → 1.00, MRR 0.91 → 0.97,
  client top-1 0.86 → 1.00 and 17 → 18 passing queries of 18. Both assignment examples
  still rank first. The model ran with outbound networking disabled. Warm HTTP p95 was
  7.7 ms on the seed (180 requests, one persistent connection).
- Alternatives: vector-only missed domain associations in the spike. A weighted sum requires
  calibrating unrelated lexical and cosine scores. A lower floor admits incidental matches.
  Keeping all ranking in SQL would make experiments depend on a running database.
- Revisit if: held-out paraphrases fall below the floor, clients crowd out relevant documents,
  the model changes, or long documents monopolise the passage pool. The small golden set
  also informed tuning, so these numbers measure regressions, not generalisation.

### D-037 Offline summaries and upgrading existing documents

- Date: 2026-12-12 · Status: accepted · TASK-013 · Refines D-008.
- Decision: keep up to three leading sentences within 300 characters, clipping the first
  if necessary. Collapse whitespace only in the summary. Migration 0008 applies the same
  rule to existing rows before requiring the columns.
- Why: a summary can end before the verbatim preview cuts through the next sentence.
  A single migration makes every row readable immediately after startup, including
  documents the idempotent seed skips.
- Alternatives: a separate reindex step would allow reuse of the Python extractor but
  leave partial rows until an operator ran it. Read-time extraction repeats work.
- Revisit if: the table grows beyond the demo scale and rewriting it in one transaction
  slows startup, or abbreviations and quoted sentences demand a richer sentence splitter.

### D-038 One bounded Groq request per upload

- 2026-12-12 · Accepted · TASK-014 · Refines D-007 and D-008.
- With a key, send a JSON-encoded document prefix to Groq in the user role. Validate the
  completion and summary separately and keep the source under application control. On failure,
  extract from the original content. See [ADR 0003](adr/0003-groq-summaries.md).
- A single deadline covers the request. Retries could delay a successful upload, and accepting
  free text would let unexpected output reach storage. The extractor already provides a result.
- Revisit if long documents omit important facts or the observed fallback rate warrants
  comparing another model or timeout.

### D-039 Keep optional type and purpose tags in keyword search

- 2026-12-12 · Accepted · TASK-015 · Resolves D-009 under PRD 003.
- [ADR 0004](adr/0004-search-tags.md) adds weight B tags from the existing summary call.
  The concept map alone is predictable but requires curated evidence phrases. A second
  inference request adds cost and latency.
- The [paired evaluation](evals/2026-12-12-search-tags.md) measured identical document
  recall@5 (1.00), MRR (0.970588) and client top-1 (1.00) with zero and full coverage.
  PRD 003 allows a tie, refining D-009's provisional suggestion to drop tags on no gain.
  Keep them because they can retrieve additional documents by purpose without another call.
- Revisit if additional candidates prove misleading, either gated metric drops on a larger
  dataset, or requiring valid tags increases summary fallback rates.

### D-040 Optional reviewer keys for every data operation

- Date 2026-12-12 · Accepted for TASK-018 · Confirms D-017, refines D-034
- The clients, documents and search routers require one `X-API-Key` whenever
  `SEARCH_API_API_KEYS` contains keys. The health check and docs stay public. Unset or
  empty configuration leaves the API open. Local seed and eval clients use the first key.
- Reviewers can use curl and Swagger without an identity provider. Two keys can overlap
  during rotation. Each grants access to the same workspace without per-user auditing.
- OAuth would require accounts. A hosting provider's browser login would complicate curl
  access. Query parameters could expose credentials in access logs.
- Revisit when individual attribution or per-advisor permissions are needed. Rotate a
  leaked key by removing it from the environment and restarting the app.

### D-041 Bundle bge-small for Vercel

- Date 2026-12-12 · Accepted for TASK-017 · Refines D-016
- Stage a pinned quantized model snapshot alongside the application at deploy time.
  Load it locally once per worker. Keep the weights out of version control.
- The [preview measurements](deployment.md#vercel-embedding-measurements) showed
  265.62 MB uncompressed before optimization, a 3.36 s first HTTP request and
  17.04 ms median warm embedding. Downloading into `/tmp` took 2.75 s for the
  first request and 17.58 ms warm. Bundling removes a network dependency during
  cold starts and cut model loading from 0.98 s to 0.34 s in this sample.
- Both fit the budget. Retain Vercel and Neon for the demo. Revisit if the full
  bundle exceeds the platform limit or cold requests exceed 10 s. Try downloading
  to `/tmp` or trimming dependencies for size, then consider a container host
  such as Fly.io or Render with the same Neon database.

### D-042 Require credentials on Vercel and seed through the in-process API

- Date 2026-12-12 · Accepted for TASK-019 · Confirms D-016 and D-040
- Only the Vercel entry point requires explicit keys and a database host. This
  prevents an omitted production setting from exposing the shared workspace.
  Requiring keys globally would break the local zero-configuration demo.
- The release machine applies migrations and seeds via Neon's direct connection.
  The in-process API uses the exact staged model and extractive summaries.
  Posting fixtures over public HTTPS would require a running deployment, a
  credential on every write and a separate way to verify the target first.
  Vercel uses the pooled URL to limit pressure on Neon as workers scale.
- Revisit for per-user permissions, concurrent releases or data imports needing
  resumable writes. See [production verification](deployment.md#first-production-run).

### D-043 Keep client searches out of local access logs

- Accepted 2026-12-12 for TASK-020.
- A search can carry a name or email in `q`. In a clean Compose run, Uvicorn
  printed the entire request URL at INFO. Disable its access log in the runtime
  image and `make serve`. Preserve application errors and startup diagnostics.
- A custom formatter could retain request counts and timings but would also need
  to remove identifying paths and query strings. The demo has no need for this
  additional logging. Revisit when operational monitoring needs per-route metrics.
- Browser history and hosting infrastructure have separate logging policies.
  Keep the shared reviewer demo limited to fictional data.

### D-044 Time two read-only semantic searches on the reviewer deployment

- Accepted 2026-12-12 for TASK-021. Keep [ADR 0005](adr/0005-vercel-neon.md)
  and [ADR 0006](adr/0006-reviewer-keys.md) in force.
- Run the same paraphrase twice before the other checks. Confirm a semantic hit in
  the first three results each time, then compare its ID and both summaries with
  the stored grant. A healthy database and the original examples alone can pass
  with broken semantic retrieval.
- Report both durations. Worker reuse and database wake-up are unknown, and two
  remote samples cannot establish a p95. The local performance target still applies
  to local measurements. Revisit if we gain worker lifecycle data and a hosted
  latency objective.

### D-045 Verify owners and documents before resuming the demo seed

- Accepted 2026-12-12 for TASK-022. Supersedes the skip rule in D-029.
- Both entry points use the public API. A 409 on client creation triggers a
  client-only search. Require one matching email, exact agreement on all submitted
  fields and a matching read by ID. Compare the owner's full document list with
  every expected title and body before adding missing documents. Read back writes
  and stop the release on any unresolved fixture. Evaluation requires fresh clients.
- Skipping a client hid three missing documents. Trusting an email alone could
  attach documents to an unrelated client. Automatic updates could overwrite
  edits. Direct SQL would bypass the API's validation and ingestion transaction.
  [ADR 0007](adr/0007-postgres-storage.md) still governs each document and its chunks.
- The demo uses one active importer. Public reads and writes are separate requests.
  Revisit persistent fixture identities and database concurrency controls if imports
  must overlap or fixture revisions must be reconciled automatically.

### D-046 Verify access and schema before restoring a build

- Accepted 2026-12-12 for TASK-023 under [ADR 0005](adr/0005-vercel-neon.md)
  and [ADR 0006](adr/0006-reviewer-keys.md).
- Prefer a corrected release when compatibility is uncertain. Only consider
  an eligible earlier build with verified current credentials, the intended
  database and support for its applied migrations and data.
- Automatic rollback could restore retired credentials because [Instant
  Rollback](https://vercel.com/docs/instant-rollback) reuses the earlier
  environment. Database changes persist independently. Undoing migrations
  to suit the previous code could lose writes.
- Keep the [recovery procedure](deployment.md#recover-a-release) manual.
  Revisit if deployments gain independent credential revocation and automated
  compatibility checks against the current database.

### D-047 Compare retrieval and generation separately on fictional data

- Accepted 2026-12-12 for TASK-025. [ADR 0008](adr/0008-advisory-judge.md)
  adds optional Opus feedback alongside D-034. Always use untagged search to hold
  retrieval constant. Use D-039's paired deterministic run to measure tag impact.
- A combined score would conceal whether ranking, factual coverage or tags changed.
  Keep separate dimensions and compare evidence by case. Model grades vary even when
  ranks agree, so a failed calibration invalidates a run and a low grade prompts review.
- Revisit automation if a larger, independently labelled set demonstrates stable agreement
  with advisors and the cost of recurring external evaluation is justified.

### D-048 Separate ranking, no-match, fact and tag checks

- Accepted 2026-12-12 for TASK-026. Refines D-034 and D-047.
- Keep ranks on the mixed list and keep the three scope thresholds. Count negative
  queries separately. Reject unscorable label types, duplicate hits and foreign records.
  Require the Rossi client first and the matching inheritance document in the top three.
- Score six fixed summary cases with explicit facts and tag rules independent of Claude.
  A fact case needs every listed detail. A tag case needs every applicable rule.
  Skip tag scoring when the extractor produces none. Record withdrawn or fabricated
  numbers separately because quoting a correction can be accurate.
- A single blended score could mask a missing amount or award credit for unavailable
  tags. Grading precision against the search fixture keys would also punish plausible
  hits absent from incomplete relevance labels. Revisit after independent relevance
  labelling or when the examples or supported languages change.

### D-049 Freeze cases and alternate the order of prompt and model comparisons

- Accepted 2026-12-12 for TASK-027. Follow-up to D-048.
- Compare the two previously recorded prompts on the same twelve new fictional
  documents and two Groq models. Reverse variant order for the repeat. Count
  failures, fact checks, tag checks and distractor mentions separately.
- Tuning the prompt on these examples would turn them into development examples.
  Independent rules avoid judge variation and miss some valid paraphrases.
  Revisit the scorer with independently labelled examples before any promotion.

### D-050 Bound collection responses and page through maintenance work

- Accepted 2026-12-12 for TASK-028. [ADR 0009](adr/0009-pagination.md) supersedes
  the 50-candidate ceiling and unlimited document lists.
- Keyset pagination preserves order across ties and new arrivals. An offset over
  a checked hybrid window keeps fusion stable without retaining user queries.
  Arrays remain compatible. The new list default requires a version bump.
- Revisit window depth and CPU costs using traffic data. [Load measurements](evals/2026-12-12-search-pages.md#scale-check)
  cover local synthetic traffic only.

### D-051 Separate hosted checks from disposable writes and bound input work

- Accepted 2026-12-12 for TASK-029. [Walkthrough](demo.md).
- Exercise the shared alias with seeded reads and expected rejections. Keep
  successful inserts on an isolated loopback stack because there is no delete
  operation. Revisit hosted writes with a disposable hosted database.
- Check authentication before reading POST bodies. Count actual bytes, including
  chunked uploads, up to 1 MiB. This accommodates the 100,000 character document
  limit even with common JSON escapes. Exceptionally verbose encodings may need
  compact UTF-8. Reject NUL before model or database calls.
- Each process has ten database connections and at most 40 waiting borrowers.
  A full queue or timeout returns 503. Unlimited waiting can exhaust memory.
  Tune per-instance limits against observed concurrency and database capacity.

### D-052 Delete by ID in a single transaction

- Accepted 2026-12-12 for TASK-030. Extends D-051 under the shared workspace
  permissions in [ADR 0006](adr/0006-reviewer-keys.md).
- API 0.3 deletes permanently. Use existing indexed foreign key cascades for
  documents and chunks. Count affected rows to distinguish a 204 from a 404
  even for concurrent requests. Accept only hyphenated UUIDs on destructive
  routes because the UUID parser silently discards misplaced hyphens.
- A soft delete would require filtering every search channel and retaining
  removed data. Revisit retention, recovery and separate delete permissions
  before using real customer data. Every accepted reviewer key can delete
  any demo record, so automated deletes remain restricted to local fixtures.
- Reindex locks the surviving document row only after embedding. A concurrent
  deletion either wins first and the rebuild skips the document, or follows
  the index replacement and removes the new chunks as well.

### D-053 Host the playground with the API

- Accepted 2026-12-12 for TASK-031. Serve the HTML and local assets from
  FastAPI so Docker and Vercel run the same UI without a frontend build or
  cross-origin credentials. Only the auth requirement and app version enter
  the page template. The key stays in tab memory.
- Use the existing endpoints for samples. Uploading two documents is a
  sequence of independent writes. Surface partial success so users can inspect
  the client and recover. Revisit a bulk API if sample sets grow.
- Playwright runs against an isolated loopback stack. It exercises actual
  database and model behavior without changing the shared fixtures.

### D-054 Use a neutral reviewer domain

- Accepted 2026-12-12 for TASK-032. Use a project domain for reviewer links and
  the exact-origin check instead of an account-specific address. Keep the
  existing deployment project and database. Verify the alias before sending
  credentials and update both the docs and the allowlist if it moves.

### D-055 Record the playground on a disposable stack

- Accepted 2026-12-12 for TASK-033. The README keeps setup, two runnable
  searches with response excerpts and links to the recordings. Longer examples,
  operational settings and test instructions live in the linked guides.
- Record Chromium with real API calls, a temporary key, PostgreSQL and the
  local embedding model. This covers writes and cleanup without exposing
  hosted credentials or changing shared data. Mock responses would miss
  indexing and persistence failures. Check the hosted release separately.
- Store four captioned H.264 MP4 files alongside the code so reviewers can
  watch without running the stack or signing in to another service. Revisit
  release attachments if frequent recordings make clones expensive.

### D-056 Serve Swagger UI from the API origin

- Accepted 2026-12-12 for TASK-034. A reviewer saw a blank page when the CDN
  script was unavailable. The HTML and schema both returned 200, which was
  enough for the previous smoke test. Serve the pinned JS and CSS alongside
  the app, defer startup until the bundle loads and keep schema and playground
  links visible if scripts fail. This adds about 2 MB to the package and
  avoids a Node build or runtime downloads.
- The [asset directory](../src/search_api/web/swagger/) includes the JS bundle,
  CSS, LICENSE, NOTICE and bundle license text from `swagger-ui-dist@5.36.0`
  on npm. Only `init.js` is project code. Refresh from the published npm
  tarball when upgrading Swagger UI, retain the notices and rerun
  `make test-playground` with its third-party request block. The hosted
  smoke check fetches the local assets and checks MIME types and contents.

### D-057 Name path parameters after the resource they identify

- Accepted 2026-12-12 after the requirements audit. The brief's sketch names the
  parameter of `POST /clients/{id}/documents` `id`. The implementation names it
  `client_id`, and likewise `document_id` on `/documents/...`. The URL, request,
  response and status codes are identical, so HTTP callers see no difference. Only
  the OpenAPI parameter name changes, and with it the argument name in clients
  generated from `/openapi.json`.
- Why: the name says which resource the segment identifies, which stays unambiguous
  when routes nest (`/clients/{client_id}/documents/{document_id}`). It matches the
  `client_id` field in Document responses, and the handler argument does not shadow
  Python's `id()`. FastAPI derives the OpenAPI name from the handler argument, so
  this was a side effect of the code at first. It is recorded here as a deliberate
  choice.
- Alternative: keep `{id}` in the spec with an alias in the handler. That is an exact
  match with the sketch, but the parameter name is less clear once routes nest.
- Revisit if the reviewers generate a client from the original sketch and need the
  exact parameter names.

### D-058 Only a lost database connection is a 503; other database errors are a 500

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-035, PRD 006) · Refines: D-012
- Decision: [`pooled_connection`](../src/search_api/db/pool.py) is the only place that maps
  database errors. `psycopg.OperationalError` becomes `DatabaseUnavailable` → `503`. That class
  covers a refused or dropped connection, `PoolTimeout`, a full wait queue (`TooManyRequests`),
  a terminated backend and a cancelled statement. Every other `psycopg.Error` (bad SQL, a missing
  table or column, rejected data, an unexpected constraint) propagates unchanged. The generic
  handler answers `500` with a fixed body and logs `unexpected <ExceptionType> during <METHOD>
  <path>`. Uvicorn then logs the traceback. The three adapter blocks that turned every
  `psycopg.Error` into `DatabaseUnavailable` are gone. A schema that is not migrated is now a
  `500`, not a `503`.
- Why: a `503` with "Try again shortly" tells the client to retry. A SQL bug or a schema drift
  fails the same way on every retry and looks like an outage on dashboards. A `500` with a typed
  log line and a traceback points at the bug. The pool helper already wrapped every query, so
  removing the broad blocks made it the single mapping without new code.
- Alternatives: (1) keep every `psycopg.Error` as `503`, which hides bugs as outages. (2) Wrap
  non-connection errors in a new `DatabaseError` with its own `500` handler that logs only the
  type and SQLSTATE. The server log would then carry no psycopg message at all, but it would also
  lose the traceback and add an exception and a handler that duplicate the generic one. (3) Map by
  SQLSTATE class in our code. psycopg's `OperationalError` already groups classes 08, 40, 53–58
  and F0.
- Revisit if: the server log must never hold a psycopg message. Uvicorn's traceback includes it,
  and an integrity error's `DETAIL` names the rejected values. Take alternative (2) then. Also
  revisit if a non-transient `OperationalError` such as `ProgramLimitExceeded` shows up as a
  `503`.

### D-059 Eval tooling is a top-level `evals` package run from the repository root

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-036, PRD 006) · Supersedes: the
  TASK-009 design note "Harness in `src/`, data in `evals/`" · Refines: D-034
- Decision: the golden runner, metrics, report, scorers, Groq holdout and Opus judge moved from
  `src/search_api/evals/` to the top-level [`evals/`](../evals/) package, beside
  `evals/datasets/`. It is not installed. `python -m evals…` resolves it from the working
  directory, so every `make eval*` target runs from the repository root as before. Pytest finds it
  through the same root as `tests`, `ty` through the project root and ruff treats it as
  first-party (`src = [".", "src", "tests"]`). `evals` imports `search_api`, never the reverse.
  [`test_package_boundary.py`](../tests/unit/test_package_boundary.py) pins both directions.
- Why: the runtime image (`COPY src`), the wheel (`packages = ["src/search_api"]`) and the Vercel
  stage (`git archive … src/search_api`) all take the runtime package whole. Moving the code out
  removes 1.6k lines of evaluation code from every runtime artifact without exclusion rules.
- Alternatives: (1) keep it under `src/search_api/` and strip it at build time (a Dockerfile
  `rm`, the old `.vercelignore` line). Three exclusion rules to keep in sync, and the wheel still
  ships it. (2) A second distribution, e.g. a uv workspace member `search-api-evals`. Clean
  packaging, but a second `pyproject.toml` and lock entries for a tool that only runs from a
  checkout. (3) Name the package `search_api_evals` to avoid the generic `evals` name. The folder
  already exists and holds the data, and nothing installed is called `evals`.
- Revisit if: the eval tooling must run outside a checkout (e.g. against an installed wheel), or a
  dependency starts installing a top-level `evals` module. Take alternative (2) then.

### D-060 One ASGI middleware checks the reviewer key and caps the body

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-037, PRD 006) · Refines: the
  implementation of [ADR 0006](adr/0006-reviewer-keys.md), D-040 and the D-051 body cap ·
  Supersedes: the TASK-018 design note on the route wrapper
- Decision: [`RequestGuard`](../src/search_api/web/auth.py) is a pure ASGI middleware. It reads
  `X-API-Key` from the headers once, before any route runs, and answers a missing, wrong or
  repeated key with the `401` problem and `WWW-Authenticate: ApiKey`. It still compares SHA-256
  digests with `hmac.compare_digest` against every configured key. It then wraps `receive` so a
  body over 1 MiB of actual bytes, chunked or not, raises the `413` problem inside the route's
  body read. With keys configured, every path needs a key except an explicit public list: `/`,
  `/health`, `/docs`, `/redoc`, `/openapi.json`, `/docs/assets/…` and `/playground/…`. An
  unknown path or wrong method without a key is therefore a `401`, not a `404`/`405`. With no
  keys nothing is checked and only the cap applies. The accepted key's SHA-256 hex digest goes on
  `request.state.api_key_fingerprint` for a later per-key stage. `data_router` now only lists the
  `ApiKey` scheme and the `401` in `/openapi.json`, so Swagger's Authorize still sends the key.
- Why: the `APIRoute` subclass checked the key in a route wrapper (because FastAPI parses JSON
  before dependencies) and again in the router dependency, so every POST compared the key twice
  (four `compare_digest` calls with two keys; now two). A middleware runs before any parsing by
  construction, so the ordering needs no explanation. The module is flat and slightly shorter
  (80 lines, was 82) while adding the fingerprint and the public list.
- Alternatives: (1) FastAPI 0.167's built-in `max_body_size`. Its middleware sits outside ours
  and, when `Content-Length` exceeds the limit, replaces whatever response the app starts with a
  plain-text `413`. An unauthenticated oversized POST would get `413` instead of `401`, and the
  body would not be problem+json. (2) A single router dependency plus a separate size limit.
  FastAPI decodes the JSON body before dependencies run, so a malformed unauthenticated POST
  would get `422`, which is the reason the route wrapper existed. (3) Protect only the data
  prefixes (`/clients`, `/documents`, `/search`) and pass everything else. Fewer surprises for
  unknown paths, but a new router would be open until someone remembers the list; the public list
  fails closed.
- Revisit if: the app is served under a `root_path` (the public list matches the full path), a
  public route is added (add it to the list; a test pins the open paths), or the next task needs
  more than the key's identity on the request.

### D-061 Client substring terms must start a word; the email's top-level domain is not one

- Date: 2026-12-12 · Status: accepted · Source: rec + spike (TASK-038, PRD 006; search-lab E1 and
  [the before/after report](evals/2026-12-12-search-word-starts.md)) · Refines: D-006, the
  substring tier of D-032 · The Fake part is superseded by D-063 (the Fake no longer matches)
- Decision: a query term counts toward the substring tier (`0.8`) only when it **starts a word**
  of the first name, last name or email. A word starts at the beginning of the field or right
  after a character that is not a letter or digit. `ann` matches Ann and Annabel, not Joanna or
  Hannah. `NevisWealth` matches the domain word `neviswealth`, and `doe@neviswealth` matches from
  `doe`. A term that begins with a symbol (`@neviswealth.com`) is anchored by that symbol. A
  term of letters and digits may not start the email's **last word**, its top-level domain. So
  `com`, `it` and `jp` no longer match every `.com`, `.it` or `.jp` client, while
  `neviswealth.com` still does, because it starts at `neviswealth`. Postgres checks each term
  with a bound regex (`~ ANY` per field, `~ ALL` over `search_identity`, symbols escaped). The
  `LIKE '%longest term%'` anchor stays as the GIN index condition, and the regexes recheck its
  rows. The Fake builds the same patterns with Python `re`, and the shared contract suite pins
  both. Exact, fuzzy and description tiers are unchanged. A fragment inside a word can still
  surface there when its trigram similarity reaches 0.3.
- Why: a substring scores `0.8`, the same as a real identifier match, so fragments inside words
  were false positives ranked high. On the golden seed, `q=a` returned all eight clients at
  0.8. On 20k synthetic clients `a` matched every client, `ann` matched 4,005 and `com` 2,863.
  Now they match 2,671, 1,335 and 0. The golden eval is identical before and after (18/18,
  MRR 0.97, recall@5 1.00), and the whole candidate query got faster for short terms
  (`a` 226 → 74 ms). Names, emails and company names are typed from their start, so the
  word start is where the user's intent is. Top-level domains are shared by thousands of
  clients and identify none of them.
- Alternatives: (1) search-lab E1: only terms shorter than four characters must start a word,
  while longer terms match anywhere. It has the same eval and fewer lost matches
  (`wealth` still finds `neviswealth`), but `anna` would still put Joanna at 0.8 beside Anna.
  It also adds a magic length and two rules to explain. (2) Keep infix matches but score them
  below word starts, e.g. a new tier between substring and fuzzy. That changes the score
  bands and the cursor priority for a rare case. (3) Strip the top-level domain from a
  generated column. That needs a migration and would break `neviswealth.com`, which spans
  into the domain. (4) A `\m` word-boundary escape. Postgres treats `_` as a word character
  there, while the email-words column splits on it.
- Revisit if: advisors search for the second half of compound names or domains (`wealth` for
  NevisWealth, `smith` for Goldsmith) and expect identifier matches (take alternative 1 or
  2). Revisit also if second-level domains (`co` in `.co.uk`) show up as noise, or if the
  database locale's `[:alnum:]` disagrees with Python's Unicode letters for non-Latin names.

### D-072 Concept map 2026-12-12.2: short purposes guarded by evidence, filler words not required, checked on held-out queries

- Date: 2026-12-12 · Status: accepted · Source: spike + rec (TASK-046, PRD 006; search-lab E3 and
  [the before/after report](evals/2026-12-12-search-concept-map-gaps.md)) · Refines: D-035
- Decision: `CONCEPT_MAP_VERSION 2026-12-12.2` adds purposes to existing concepts. Proof of
  identity gets `id` and `identification`. Proof of address gets `evidence of address` and
  `address evidence`. Source of wealth gets `wealth source`. It also adds four concepts:
  tenancy (`lease`, `rental contract`, … → tenancy, rental and lease agreement), driving licence
  (US spellings `driving license`, `drivers license`, `driver license`, `drivers licence` → the UK
  spelling), politically exposed person (`pep`, `pep check`, `pep status` → `politically
  exposed`, `kyc questionnaire`) and equity compensation (`stock options`, `share options`,
  `ipo`, `equity compensation` → restricted stock, stock unit, RSU, grant letter, initial public
  offering). Two rules in `expand` support them. (1) A trigger that overlaps words already naming
  evidence does not fire. `id card`, `national id` and `lease agreement` stay precise. Phrases
  that are both purpose and evidence (`risk tolerance`) still trigger. (2) `FILLER_WORDS`
  (`document(s)`, `doc(s)`, `file(s)`, `copy`/`copies`, `scan(s)`, `paperwork`, `client(s)` and
  the stop words `for`, `the`, `a`, `of`) are left out of the context, so `proof of identity docs`
  requires nothing extra and `ID copy for Maria` requires `Maria`.
- Why: these are common advisor words for purposes the map already serves, and they returned
  nothing or only a client. Filler words were required context: no document says `docs`, so
  `ID docs` was empty, and a non-empty context also narrowed the semantic channel to lexical
  candidates (D-035). The lab tuned E3 on its own 40 queries, so a fresh held-out set of 17
  fictional queries (`evals/datasets/search_heldout.json`) was committed before the change and
  measured on both sides: 5/17 → 15/17 pass, document recall@5 0.25 → 0.88, MRR 0.25 → 0.84, with
  no query lost. The golden set is identical (18/18, recall@5 1.00, MRR 0.97). The lab set went
  25/40 → 33/40 (recall@5 0.55 → 0.91). The evidence guard is needed because short triggers sit
  inside evidence names: without it, `id card` would expand to every passport and licence
  (unit tests pin this).
- Alternatives: (1) Take E3 as is. It also had `kyc id` and `source of money`, which are not
  among the gaps the task names, so they were left out to keep the map reviewable. (2) Stem or
  pluralise triggers (`identity documents`). That is broader and harder to reason about, and it
  is one of the two held-out misses left, deferred rather than tuned on the held-out set.
  (3) Drop context for every unknown word. That breaks D-035's `proof of income 2023` → only
  the 2023 return. (4) Let the semantic channel find these. It does not: before the change
  `ID`, `PEP` and `IPO paperwork` returned nothing.
- Revisit if: a short trigger (`id`, `pep`, `ipo`, `lease`) produces false positives in real
  queries; `identity documents` or other plurals show up (consider plural-tolerant triggers);
  narrowing words the documents do not hold (`employee stock options`) need to stay optional,
  which would change D-035's context rule.

### D-062 Every search pages one ranked window; only document lists use a keyset cursor

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-039, PRD 006) · Supersedes: the
  client-only search part of D-050 and [ADR 0009](adr/0009-pagination.md) ("keyset pagination
  for … client-only search"). The document-list keyset cursor and the window rules stay.
- Decision: `type=client`, `type=document` and mixed search page the same way. Each request
  recomputes a ranked window of at most `SEARCH_WINDOW` (200) hits and the cursor is an offset
  bound to the query, the type and the window's ordered ids. A changed window, or a cursor from
  another query or type, is a `422`. Every search response carries `X-Search-Window: 200`. The
  client channel now takes up to 200 candidates (was 120) in every search, because it has no
  fusion and the per-channel pool of 120 only exists to keep document fusion ranks stable.
  Client-only search still skips the document channels and the embedding call. `ClientPosition`,
  the row-comparison `WHERE` with its sentinel start key in
  [`search/postgres.py`](../src/search_api/search/postgres.py) and the `after` parameter of both
  client adapters are gone; `ClientCandidateRepository.find(query, limit)` has no cursor.
- Why: two cursor models for one endpoint meant two sets of rules to document and test: a client
  cursor survived new matches, a mixed one did not, and only mixed responses had a window header.
  The keyset path also had to keep the SQL `ORDER BY`, a Python rank key and a sentinel
  (`priority 5`) in step across both adapters. One rule is shorter to read and to explain. On a
  200-client window the cost of recomputing it per page is one indexed query, as for mixed search.
- Alternatives: (1) keep the client keyset cursor, which can walk every matching client and
  survives inserts, at the price of a second rule and the plumbing above. (2) Keyset for every
  search: fused document scores depend on the whole list, so a slice cannot be continued by a
  sort key (D-050). (3) Keep the client pool at 120 for client-only search, so the window would
  be 120 for `type=client` and 200 otherwise; the header would then need a per-type value.
- Revisit if: advisors need to browse past the 200 best client matches (a query that broad
  identifies nobody; narrow it), or writes are frequent enough that window cursors keep
  expiring between pages. Then add alternative (1) back for `type=client` only, or store
  search sessions (ADR 0009 revisit).

### D-068 Client fields take the brief's shapes: any non-blank social link, `description` defaults to `""`

- Date: 2026-12-12 · Status: accepted · Source: audit N3/N4 (TASK-043, PRD 006;
  [requirements review](requirements-review.md#compatibility)) · Refines: the client field rules
  of PRD 001 (TASK-002 note in [design-notes](design-notes.md))
- Decision: (1) a social link is any non-blank string, trimmed, ≤ 2,048 chars, ≤ 10 per client,
  without NUL. `linkedin.com/in/jd`, `@jd` and `https://x.com/jd` are all stored and returned as
  sent after trimming. `null` or an omitted list becomes `[]`. (2) `email` carries
  `format: email` in the OpenAPI schema; the check itself is still D-027. (3) `description`
  defaults to `""`, not `null`. Omitted and `null` input are stored as `""`, and every response
  (create, read, search) returns a string. Rows stored before this change with a NULL description
  read as `""` too, because the same domain type normalises database rows. No migration. The
  request schema still documents `null` as accepted for both fields. The response schema types
  `description` as `string` and `social_links` as `array`. API version 0.3.0 → 0.4.0, since a
  0.3 consumer could test for `null`.
- Why: the brief types `social_links` as an optional array of strings and `Client.description` as
  `string` ([sketch](assignment/openapi-original.yaml)). The http(s) rule rejected handles and
  bare hosts that advisors paste, and a client generated from the sketch can fail on `null`
  (Kotlin and TypeScript non-null strings). We never treated `null` and `""` differently: both
  meant "no description", and the API already accepted `""`. One spelling removes that ambiguity.
  Nothing in the code reads links as URLs. The playground does not render them, and search does
  not index them. So no consumer depends on the http(s) rule.
- Alternatives: (1) keep `description: null` and document the difference. No contract change,
  but the reviewed incompatibility stays, and `null` and `""` remain two ways to say the same
  thing. (2) Backfill NULL to `''` with a migration and add `NOT NULL DEFAULT ''`. Cleaner
  storage, but it needs a migration on the hosted database for a value the model already
  normalises. (3) Keep URLs but accept scheme-less ones (`linkedin.com/...`). That still rejects
  `@jd` and needs a URL guesser. (4) Normalise links (add `https://`, lower-case hosts). That
  rewrites user input, and D-027 already chose to keep what was submitted.
- Revisit if: something starts rendering links as anchors (then validate or sanitise the scheme
  on output, e.g. allow only `http(s)` hrefs), an update endpoint needs to tell "clear" from
  "unchanged" (`null` vs omitted), or the hosted data should be backfilled (alternative 2).

### D-073 Keep `BAAI/bge-small-en-v1.5`; with a multilingual requirement, switch to int8 `multilingual-e5-small`

- Date: 2026-12-12 · Status: accepted (keep) · Source: spike (TASK-049,
  [embedding benchmark](evals/2026-12-12-embeddings.md)) · Confirms D-004, D-036 and D-041 (no
  supersession) · Refines D-021
- Decision: production keeps fastembed's quantized `BAAI/bge-small-en-v1.5`, with no query
  instruction and the 0.67 floor. If advisors need non-English queries or documents, the
  candidate is `multilingual-e5-small` in its int8 ONNX export (`Xenova/multilingual-e5-small`,
  `query: `/`passage: ` prefixes, floor about 0.80, still 384 dimensions). The owner decides
  whether to adopt it. Nothing in production changed.
- Why: 21 configurations of 19 models ran through the production pipeline on a fresh database
  each. Every model was scored at its own best golden floor. Baseline: golden 18/18 (recall@5
  1.00, MRR 0.97, client top-1 1.00), held-out MRR 0.84 (15/17), multilingual MRR 0.32 (14/32),
  no negative false positives. 67 MB of model files, a 266 MB Vercel bundle, 2.5 ms per query,
  11.5 ms per chunk and 363 MB peak RSS. No English model that fits Vercel cleared the bar of
  "same golden passes, no new false positives, +0.10 held-out MRR". `all-MiniLM-L6-v2` (0.91)
  gains one held-out query, which is noise at this size. `jina-v2-base-en` (0.91) and `gte-base`
  (0.94) do not fit Vercel (747 and 635 MB) and add 4 and 3 multilingual false positives. Arctic xs/s/m, nomic v1.5 and potion tie or
  lose. The documented BGE query instruction made no English difference and lowered multilingual
  MRR from 0.32 to 0.27. Multilingual: the int8 e5-small gives multilingual MRR 0.63 (25/32) with
  golden 18/18 and held-out MRR 0.94. It fits Vercel (334 MB bundle, 1.7 ms per query, 0.42 s cold
  load, 736 MB peak RSS) and keeps the `vector(384)` column. `multilingual-e5-large` scores 0.66,
  but its model files are 2.25 GB. The fp32 e5-small is 487 MB. `paraphrase-multilingual-MiniLM`
  reaches 0.61 but scores 0.33 on Romanian.
- Caveats: e5-small's best golden floor is a single point (0.80 passes 18, 0.75 passes 16
  and 0.85 passes 17). At 0.67 it lets `quantum chromodynamics` through. Its golden client top-1 is
  0.86: once the semantic channel agrees with the lexical one, `vineyard` ranks the sale
  agreement above Sofia Rossi's description (the D-036 ceiling case). It adds one multilingual
  false positive. fastembed 0.9.1 does not list e5-small, so production would need the same
  `add_custom_model` registration the benchmark uses. FTS and the concept map stay English-only
  (D-021). German is e5's weakest language (MRR 0.50 small, 0.33 large); only `paraphrase-multilingual-MiniLM` reaches 0.83 there. The datasets are small (17 to
  32 queries), and the golden set tuned the floors.
- Alternatives: (1) Switch to `bge-base` or `gte-base` for English. After floor tuning,
  bge-base gains only 0.04 held-out MRR. gte-base gains 0.10 but adds 3 multilingual false
  positives and does not fit Vercel. Both use about 3.4 times the ingest CPU per chunk and need a
  768 column, and bge-base nearly fills the bundle (417 MB). (2) Switch to e5-small
  now. That is a better multilingual and held-out result, but it is not asked for. It brings a
  brittle floor, the client top-1 regression above and a custom model registration. (3) Switch
  to `multilingual-e5-large`. It is the best multilingual result, but too big for Vercel (2.45 GB
  bundle, 1.7 GB RSS, 36 ms per query).
- Revisit if: a multilingual requirement arrives (follow the report's migration sketch:
  same column, `make reindex`, floor re-tune, plus a `simple` FTS configuration). Also revisit
  when fastembed lists e5-small natively, held-out queries grow and bge-small falls behind by
  more than about two queries, or Vercel's bundle limit changes.

### D-074 Embedding benchmark: one worker process and fresh databases per model, floor moved by composition

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-049) · Refines D-034, D-059
- Decision: `make eval-embeddings` plans candidates from the pinned fastembed's
  `list_supported_models()` (`evals/embeddings/candidates.py`). Every model that is not run has a
  recorded reason, and a unit test fails on unclassified newcomers. Each model runs in its own
  worker process, loaded offline after a separate download step, against one fresh database per
  dataset. Those databases are migrated in memory with the model's `vector(N)` (exactly one
  `vector(384)` must exist, at most 2000 dimensions for HNSW). The worker composes the production
  services with two eval adapters: `PrefixedEmbedder` (prefixes, query cache, timings) and
  `FlooredDocuments`. `FlooredDocuments` shifts every semantic similarity by `0.67 − floor`, so the
  unchanged ranker's 0.67 filter acts as the swept floor while order and RRF ties stay the same.
  The floor is swept from 0.30 to 0.90 on golden only. The pick is most passes, then fewest false
  positives, then MRR, then recall, and an even plateau takes the higher middle floor.
- Why: a process per model makes peak RSS and cold load that model's own. Fresh databases keep
  one model's vectors out of another's results. The similarity shift tests any floor without
  making `SEMANTIC_FLOOR` configurable in production code that another task owns. Tuning only on
  golden keeps the held-out and multilingual numbers honest.
- Alternatives: (1) a floor parameter on `rank_documents`/`SearchService`. That is a production
  change for an eval-only need. (2) One process for all models. ru_maxrss is a high-water mark,
  so every model after the largest would report its RSS. (3) A parameterised migration in
  `migrations/`. That changes the production schema files for an experiment. (4) Run only what
  fastembed lists. That leaves out the owner's `multilingual-e5-small`, so the benchmark registers
  it explicitly and labels it `custom`.
- Revisit if: the ranker's floor logic changes, since the shift relies on a single `>=` threshold
  over the rank. Also revisit if fastembed adds query/passage prefixes itself (they would double
  up), or if a model with more than 2000 dimensions becomes a candidate (it would need
  `halfvec` or no HNSW).

### D-063 Search matching is tested only against Postgres; the search Fakes are scripted

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-040, PRD 006 item 6) · Refines: D-015
  (test lanes) · Supersedes: "matching lives twice, one contract" (TASK-006/007 notes in
  [design-notes](design-notes.md)) and the sentence of D-061 that the Fake builds the same
  word-start patterns.
- Decision: the two candidate ports and their in-memory Fakes stay (AGENTS.md non-negotiable 5),
  but the Fakes no longer imitate Postgres. A test scripts what a query returns
  (`InMemoryClientCandidates.script(query, *candidates)`, same for documents), so unit tests drive
  ranking, fusion, paging, the concept-map wiring and the HTTP layer with the candidates Postgres
  would return. `search/trigram.py`, the Python word-start patterns, the FTS word lists, ranks and
  snippet builder are deleted. A query nobody scripted gets a plain case-insensitive substring
  match over the stored rows (names, email and description for clients; title, content and tags,
  plus any concept-map phrase whose context is present, for documents). That keeps fakes mode
  (`SEARCH_API_USE_FAKES`, `make serve` without a database, the in-process seed) usable for a
  local demo: on the golden seed `NevisWealth` lists John Doe and `address proof` lists the utility
  bill first. It has no typo tolerance, word starts, stemming or `<mark>` snippets, and no test
  asserts more than "the obvious row is found".
  The shared contract suites (`tests/contracts/client_candidates.py`,
  `document_candidates.py`) now hold only what a scripted Fake can honour: a blank query finds no
  client, client candidates are ordered strongest tier, closest typo, newest and then capped,
  document candidates best rank then newest and capped, and semantic search scores each document by
  its best stored chunk. Each lane supplies a `script` hook: the Fake records the candidates,
  Postgres ignores it and matches its rows. Every matching case (which rows a query finds, with
  which tier, fields, terms, ranks and snippets, odd input, accents, word starts, top-level domains,
  expansions and their context) moved into the Postgres test classes in `tests/db`, where it already
  ran; app-level matching cases from `tests/unit/test_search_api.py` moved to
  `tests/db/test_search_api.py`. The brief's two examples are pinned at unit level through scripted
  candidates (with the concept-map phrases the service passed asserted), in the db lane over the
  golden seed, and in the e2e walkthrough.
- Why: two implementations of one matcher meant every matching change (D-061 word starts, D-033
  FTS) was built twice, and the Fake's docstrings listed where it still differed (`unaccent` vs
  NFKD, no stemming, word counts instead of `ts_rank`, one snippet window instead of
  `ts_headline`). A unit test that passed against the Fake could therefore pin behaviour that
  Postgres does not have, while Postgres was already running every contract case. Scripting makes
  each unit test state the candidates it depends on and removes ~130 lines of Python that existed
  only to agree with SQL. The deleted trigram parity test checked a module that no longer exists;
  `pg_trgm` itself is the only similarity now (`Jon Doe` = 6/11 and the Noah Wealthy near miss,
  0.25 < 0.3, are asserted in `tests/db`).
- Alternatives: (1) keep the parity Fakes and the shared suite: honest coverage in both lanes, but
  the double implementation and its documented gaps stay, and the cost grows with every matching
  rule. (2) Scripted-only Fakes, empty results for any unscripted query: the purest test double,
  but fakes mode would return `[]` for every search, so `make serve` with fakes and the in-process
  demo stop being useful. (3) Run unit-lane search tests against a Postgres container: one matcher,
  but the unit lane would need Docker, which D-015 rules out.
- Revisit if: fakes-mode demos need typo tolerance or highlights (then point the demo at Postgres,
  `make up`, rather than growing the Fake again), or a unit test starts asserting substring-fallback
  details beyond "the obvious row is found" (script it instead).

### D-069 Each reviewer key has a request budget counted in Postgres

- Date: 2026-12-12 · Status: accepted · Source: owner decision 2026-12-12 + rec (TASK-044,
  PRD 006) · Refines: the consequences of [ADR 0006](adr/0006-reviewer-keys.md) ("each key grants
  read and write access") and D-060's per-key stage
- Decision: the reviewer key stays the only credential, and each accepted key now has two
  budgets in fixed clock windows: `SEARCH_API_READS_PER_MINUTE` (default 60) for `GET`, `HEAD`
  and `OPTIONS`, and `SEARCH_API_WRITES_PER_HOUR` (default 30) for every other method.
  [`KeyRateLimit`](../src/search_api/web/rate_limit.py) is a pure ASGI middleware inside
  `RequestGuard`. It reads the fingerprint `RequestGuard` left on the request and spends one
  request through [`RateLimiter`](../src/search_api/rate_limit/__init__.py). The request over the
  budget gets a fixed `429` problem with `Retry-After` (seconds to the window's end) before the
  route runs. Rejected requests count too. The count goes through the `RequestCounter` port.
  [`PostgresRequestCounter`](../src/search_api/rate_limit/postgres.py) runs one statement per
  request: an upsert into `rate_limit_windows` (migration `0010`, primary key
  `(key_fingerprint, bucket, window_start)`) with a CTE that deletes the same key's older windows
  for that bucket. The in-memory Fake mirrors it, and a shared contract suite covers both. A
  lost connection during the check is the `503` problem (D-058), answered by the middleware
  itself because the app's exception handlers sit inside it. Any other database error is the
  generic `500`. Neither runs the route, and the key check always comes first. Keyless local
  mode and public paths are not counted. Logs name the bucket and route, never the key or its
  fingerprint. The table stores the SHA-256 fingerprint, never the key. Groq stays off on the
  hosted demo (owner decision), so the budgets bound Neon and Vercel use, not vendor spend.
- Why: ADR 0006's consequence was that a leaked or over-eager key had unlimited access to free
  tiers that throttle or suspend when exhausted. Counts must survive across Vercel instances,
  which share no memory, and Neon is the only shared state. One atomic upsert per request
  cannot lose a concurrent hit: the DB test runs 20 hits over two pools and gets totals 1–20. Only
  fingerprints of accepted keys reach the table, so an attacker without a key cannot grow it,
  and the per-key cleanup keeps it at about two rows per used key. A middleware after the key
  check refuses before FastAPI reads or validates a body, like D-060. The owner's suggested
  defaults fit the repository's own hosted checks: `make test-live` spends 6 reads and a hosted
  `make test-e2e` 42 reads and 7 writes (measured on a local stack). The disposable stacks seed
  and walk the assignment with one key in seconds (80 reads, 44 writes), so their Compose
  overrides raise both budgets. The budget slows a leaked key, it does not make abuse free: a
  key running flat out at 60 reads a minute still sends about 2.6 million requests a month.
  Rotation (ADR 0006) remains the response to a leak.
- Alternatives: (1) in-process memory: free and fast, but each serverless instance would get its
  own budget. (2) A hosted Redis (Upstash): the usual tool, but a second service, account and
  secret for a demo with one or two keys. (3) Sliding window or token bucket: smoother at window
  edges, but a fixed window allows at most twice the budget across one boundary, which is
  enough to protect a free tier, and it needs one row and one statement. (4) A FastAPI
  dependency on the data routers: exception handlers would apply for free, but FastAPI parses
  the body before dependencies run, so an over-budget POST with a bad body would get `422`.
  (5) Delete expired windows of every key on each request: it would also clear rows of
  retired keys, but concurrent deletes of the same rows can deadlock. (6) Vercel's firewall
  rate limiting: per IP, not per key, and outside the repository's tests.
- Revisit if: more than a handful of keys or real users appear (the extra Neon round trip on
  every keyed request then matters; consider Redis), the budgets need to differ per key,
  window-edge bursts become a problem (take alternative 3), or the free tiers still run out
  under one abusive key (lower the defaults or add a global budget across keys).

### D-070 A full document store answers 409 before any model work

- Date: 2026-12-12 · Status: accepted · Source: owner decision 2026-12-12 + rec (TASK-044,
  PRD 006) · Refines: D-069
- Decision: `DocumentService.create` refuses an upload with `DocumentLimitReached` when the
  store already holds `SEARCH_API_MAX_DOCUMENTS` documents (default 500). The web layer answers
  `409` `Document limit reached` with the detail "Delete one to make room." The check runs after
  the client lookup (an unknown client is still `404`) and before summarising or embedding.
  `DocumentRepository.count()` counts the whole store (`SELECT count(*) FROM documents`, at most
  ~500 rows). The cap applies with or without keys. It is a soft cap: two uploads at the same
  moment can both pass at 499.
- Why: storage on Neon's free tier is what a leaked key can fill permanently; the write budget
  alone allows 720 uploads a day. `409 Conflict` describes a request that conflicts with the
  current state of the target and that the client can resolve, here by deleting a document.
  Checking first spares the embedding and summary work for a refused upload. The cap does not
  depend on identity, so a local stack keeps the same rule (500 is far above the 18-document
  demo). A strict cap would need a lock or a counter row on every insert for a race that the
  write budget already bounds.
- Alternatives: (1) `507 Insufficient Storage`: WebDAV's status for a full store, but a `5xx`
  says the server failed and invites retries, and generic clients do not know it. (2) `403`:
  says the key may not do this, which is wrong after a delete. (3) `429`: mixes a permanent
  state with a timed budget, and `Retry-After` would have no honest value. (4) A per-client cap:
  a leaked key can create clients. (5) A strict cap with `pg_advisory_xact_lock` in the insert
  transaction: exact, but it serialises uploads to prevent an overshoot of a few documents.
- Revisit if: the overshoot matters (take alternative 5), clients need a per-workspace or
  per-client quota, or the cap is reached in normal demo use.

### D-071 Embedding threads follow the CPU count up to 8, Vercel keeps 2; summary and embedding run together

- Date: 2026-12-12 · Status: accepted · Source: search-lab finding + rec (TASK-047, PRD 006)
- Decision: `SEARCH_API_EMBEDDING_THREADS` (an integer from 1 to 64) sets the ONNX threads of
  the embedding model. Unset, it is `os.cpu_count()` capped at 8. The Vercel entry point
  (`api/index.py`) uses 2 unless the variable is set. Startup stops with `Invalid configuration.
  Check SEARCH_API_EMBEDDING_THREADS.` for any other value. `DocumentService.create` runs the
  summary and the embedding in one `asyncio.TaskGroup`. When one fails, the other is cancelled
  and the original exception propagates (`EmbeddingUnavailable` stays a `503`). A failing Groq
  summary still falls back to the extractive one inside `FallbackSummarizer`. The document and
  its chunks are still written in one transaction, after both finish.
- Why: one bge-small chunk took about 60 ms at the hard-coded 2 threads. Timings for a 5k-word
  upload (31 chunks) embedded in one call, median of 5:

  | Machine | 1 | 2 | 4 | 6 | 8 | 12 threads |
  |---|---:|---:|---:|---:|---:|---:|
  | macOS arm64, 12 CPUs (6 performance) | 4189 | 2282 | 1188 | 945 | 937 | 1151 ms |
  | Linux container, `--cpus=1`, reports 12 CPUs | 3386 | 3823 | 8326 | | 15991 | ms |
  | Linux container, `--cpus=2`, reports 12 CPUs | 3484 | 1802 | 2192 | | 4785 | ms |

  More threads help up to the cores a process really gets and then hurt sharply, and
  `os.cpu_count()` does not see a CPU quota. A Vercel function gets 2 GB / 1 vCPU (Standard,
  the only size on Hobby) or 4 GB / 2 vCPUs (Performance), and the size cannot be set in
  `vercel.json` ([Vercel docs](https://vercel.com/docs/functions/configuring-functions/memory)).
  The CPU count the function reports is not measured, so the entry point pins 2: best at 2 vCPUs,
  13% slower than 1 thread at 1 vCPU, and the value the deployment has run with. Memory does not
  depend on threads: peak RSS was 603–606 MB for every count above while embedding 31 chunks in
  one batch, within the 2 GB (TASK-049 measured 363 MB for the seed corpus). Through the local
  API (host, extractive summaries) a 1k-word upload went from 405 to 164 ms and a 5k-word upload
  from 2207 to 901 ms. With 2 threads the new code matches the old timings, so the gain is the
  threads. Running the summary alongside the embedding hides a Groq call (up to its 5 s timeout)
  behind the embedding instead of adding it. The extractive summary takes under a millisecond,
  so it changes nothing there. A `TaskGroup` rather than `asyncio.gather`: after an embedding
  failure `gather` would leave the Groq call running and send the text of a document that is
  never stored.
- Alternatives: (1) Keep 2 everywhere: safe, but a local or container upload stays 2.4 times
  slower. (2) Read the cgroup quota (`/sys/fs/cgroup/cpu.max`): fixes `docker --cpus`, but Vercel
  runs in a microVM, and it adds parsing for a setup nobody deploys; set the variable instead.
  (3) Cap at 4: 1188 ms against 937 ms at 8 on the laptop, with the same quota risk. (4) Set the
  variable in the Vercel project: the owner keeps Vercel and Neon settings unchanged, and a code
  default keeps a fresh project safe. (5) `asyncio.gather`: see above.
- Revisit if: a probe shows what `os.cpu_count()` reports on Vercel, the project moves to
  Performance functions, the API is deployed to a container with a CPU limit (set the variable),
  or the model changes (D-073).

### D-064 Documents top out at 0.7, below every client name or email match

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-041, PRD 006, audit N1) · Supersedes:
  the 1.0 top score with agreement in D-036 · Refines: D-011, D-033
- Decision: when at least one document appears in both the keyword and the semantic channel,
  the best document now scores `DOCUMENT_CEILING` = `FUZZY_BASE + FUZZY_SPAN` = **0.7**, the
  top of the client typo band, instead of 1.0. Other documents keep their share of the best
  fused score (`0.7 × fused / best`). Without agreement the ceiling stays 0.4 (D-036). The
  merge is unchanged: one list sorted by score, clients first on ties, then newest.
- Why: document scores are relative to the best document, so a document both channels agree
  on reached 1.0 and outranked a substring client (0.8). A memo titled "NevisWealth onboarding
  memo" listed above John Doe for `NevisWealth`, the brief's first example; the seed has no
  such document, so no test caught it. Moving the ceiling is one constant, keeps every score
  on the one scale an advisor reads (the list stays sorted by score), and keeps the order among
  documents (a common factor). 0.7 rather than a value just under 0.8 reuses an existing band
  edge, so the rule reads "documents never beat a name or email match". The golden and held-out
  eval reports are identical before and after (18/18, MRR 0.97; held-out 15/17, MRR 0.84;
  [report](evals/2026-12-12-search-document-ceiling.md),
  [held-out](evals/2026-12-12-search-heldout-document-ceiling.md)).
- Trade-off: a document whose fused score is below 4/7 of the best (0.4 / 0.7, was 0.4) now
  scores below a description-only client (0.4), and the best agreed document ties the closest
  possible typo match (0.7, client first). No golden or held-out query changed order.
- Alternatives: (1) keep document scores and sort identifier-tier clients (exact, substring)
  first in the merge: no document order changes at all, but a `0.8` client would list above a
  `1.0` document, so the list would no longer be sorted by the score it shows. (2) Absolute
  document scores (e.g. `ts_rank` normalised, or cosine similarity): rejected in D-033, it
  buries nearly every document under the description tier and needs calibrating two unrelated
  scales. (3) A ceiling just under 0.8 (e.g. 0.79): keeps documents above every typo match but
  is an arbitrary number between bands.
- Revisit if: typo matches (`0.5`–`0.7`) are seen crowding out strong documents, or an eval
  query wants a secondary document above a description-only client; then band documents
  separately (e.g. 0.4–0.7 instead of 0–0.7).

### D-065 Search degrades to keywords when the embedding model fails; document creation stays fail-closed

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-042, PRD 006, audit N2) ·
  Supersedes: fail-closed search, where `EmbeddingUnavailable` made document and mixed search a
  `503` (TASK-011 behaviour, `docs/api.md` errors table; no earlier entry recorded it) · Refines:
  D-012, D-062
- Decision: when the query embedding fails, `GET /search` answers `200` with the client and
  keyword document hits (concept map included) and the header `X-Search-Degraded: semantic`.
  `SearchService._semantic` returns the nearest passages or `None` for "model unavailable"; only
  `EmbeddingUnavailable` from the embedder is caught. A database error in either document
  query keeps its status (`503` for a lost connection, `500` otherwise, D-058). Each degraded
  search logs `search degraded to keywords: embeddings unavailable: <cause type>` at warning,
  never the query or the model's message. The window cursor is also bound to the degraded state:
  a page-1 cursor from a degraded window is a `422` once the model is back, and the other way
  round, even when both windows hold the same ids. Healthy cursors are unchanged.
  `POST /clients/{id}/documents` still answers `503` and stores nothing while the model is down.
- Why: the client and keyword channels had already run when the `503` was raised, so an advisor
  lost name, email and keyword search, the brief's two examples included, to an outage of the
  one optional channel. A header keeps the response a plain array (D-010) and tells callers and
  monitoring the results are partial. Without semantic matches no document is in both lists, so
  documents score at most 0.4 and the same ids can come back in the same order with other
  scores; binding the mode into the cursor scope keeps every page of a walk ranked the same way,
  for one extra token in a string. Creation stays fail-closed because a document stored without
  vectors would never be found by meaning, with nothing telling the advisor; the only repair is
  `make reindex`.
- CORS: the API sets no CORS headers (no CORS middleware, none in `vercel.json`); the playground
  and Swagger UI are served from the API origin (D-053, D-056). So there is no
  `Access-Control-Expose-Headers` to extend.
- Alternatives: (1) keep the `503`: correct but throws away results already computed. (2) Degrade
  without a header: callers cannot tell partial results from a real miss. (3) Rely on the
  ids already in the cursor scope: rejects most mixed walks for free, but not one whose ids and
  order match while scores differ. (4) Carry the degraded state in the cursor and rank page 2
  without the model even when it is back: needs the cursor parsed before ranking and skips a
  healthy model. (5) Store documents without vectors and backfill later: needs a pending state,
  a backfill job and a way to show that a document is not yet semantically searchable. (6) A
  flag in the body: breaks the top-level array contract.
- Revisit if: CORS is added (expose `X-Next-Cursor`, `X-Search-Window` and
  `X-Search-Degraded`), a long outage floods the log with one warning per search (log the
  transition instead), or ingest must accept documents during a model outage (alternative 5).

### D-066 The three search channels run at once; the pool queue holds 50 searches

- Date: 2026-12-12 · Status: accepted · Source: spike (TASK-045, PRD 006, audit N5, search-lab E2)
  · Refines: D-051 (the wait queue), D-065
- Decision: for a mixed or `type=document` search, `SearchService` runs the client lookup, the
  keyword lookup and the semantic channel (embed the query, then nearest passages) in one
  `asyncio.TaskGroup`. Each channel borrows its own pooled connection and returns it when its
  query ends. A failure cancels the other two and propagates as itself, not as an
  `ExceptionGroup`, the same way as `DocumentService.create` (D-071): a lost connection in any
  channel is still a `503`, any other database error a `500` (D-058), and a failed embedding
  still degrades the page to keywords (D-065). Client-only search still makes one client query
  and never calls the model. The pool keeps 10 connections per process and its wait queue grows
  from 40 to 140 borrowers, so it still holds the 50 requests in flight that D-051 sized it for.
- Why: the channels are independent until fusion, so a search cost the sum of three database
  round trips plus the embedding; now it costs the slowest channel. Mixed searches over the 18
  golden queries, one local uvicorn worker on macOS, local Postgres, the real bge-small model,
  360 timed requests after warm-up:

  | Data | p50 before → after | p95 before → after | 8 clients, req/s before → after |
  |---|---|---|---|
  | golden seed (8 clients, 18 documents), 3 runs | 11.0–11.8 → 8.3–8.4 ms | 12.4–16.0 → 10.3–11.0 ms | 242–260 → 244–254 |
  | plus 5,000 clients and 20,000 documents (synthetic), 2 runs | 32.8–35.4 → 12.8–13.9 ms | 51.9–58.8 → 27.9–28.4 ms | 100–120 → 126–138 |

  The golden seed is too small for the database to matter much: embedding the query dominates
  and throughput stays CPU-bound. At 5k/20k the database share grows and the gain with it
  (search-lab E2 measured 19.5/48.6 → 10.6/40.0 ms and 124 → 167 req/s with 4 workers on its own
  generator, which is not in this repo). Four uvicorn workers on the same laptop showed the same
  latency gain, but their throughput was noise (82–139 req/s either way): four model copies with
  8 ONNX threads each compete with Postgres for 12 CPUs. Eval report unchanged (18/18,
  MRR 0.97, every result identical).
- Pool: a search now holds up to three connections at once; before it held one at a time. The
  rate limit check (D-069) spends its upsert and returns its connection before the route runs, so
  a keyed search still peaks at three. No channel holds a connection while it waits for another,
  so the pool cannot deadlock. With the old queue of 40, a burst of 50 simultaneous searches on a
  warm pool got `503`s (`TooManyRequests`); with 140 all 750 searches of three keyed bursts of 50
  answered `200`, as all 250 did before this change. At 100 simultaneous searches both versions
  shed some load with `503` (97 and 39 of 500 keyed). A queued borrower is a small future and
  still waits at most `SEARCH_API_DATABASE_TIMEOUT_S`, so the larger queue bounds memory as
  before, in requests. Vercel: Fluid compute, the default for new projects since 2025-04-23, lets
  one instance of a Python function serve several invocations at once
  ([docs](https://vercel.com/docs/fluid-compute)); the pool is per instance, so one instance never
  holds more than 10 Neon connections, however many requests it serves. Neon: the deployment uses
  the pooled URL (PgBouncer in transaction mode, `max_client_conn` 10,000, a server pool of 90%
  of `max_connections` per user and database, 112 connections at 0.25 CU;
  [docs](https://neon.com/docs/connect/connection-pooling)). About ten busy instances fill that
  at the smallest compute, and PgBouncer queues further transactions instead of refusing them.
  Each channel is one transaction, so transaction pooling keeps working (the client query's
  `set_config(..., true)` is transaction-local). A cancelled channel does not leave its query
  running: psycopg sends Postgres a cancel request when its task is cancelled and returns the
  connection rolled back (DB test: a client query stuck behind `LOCK TABLE` is stopped when the
  keyword query loses its connection, and the pool reports no bad return).
- Alternatives: (1) `asyncio.gather` (the search-lab diff): on a failure it leaves the other
  channels running, so a query holds its connection after the `503` was sent (the DB test shows
  it still waiting on the lock). (2) Keep the queue at 40: 50 simultaneous searches would get
  `503`s that sequential search did not. (3) Raise `max_size` instead: more Neon connections per
  instance for no latency gain at today's load, and it multiplies with Fluid instances. (4) One
  connection with a psycopg pipeline: the semantic query needs the embedding first, so only two
  of the three statements could share it, and the pipeline couples their error handling.
- Revisit if: one instance sees more than 50 simultaneous searches (raise both numbers
  together), Neon reports PgBouncer waits at 0.25 CU (raise the compute or lower `max_size`), or
  a fourth channel is added (the queue counts three borrowers per search). A cold pool opens
  with one connection and grows one at a time, so a burst before it has grown can still exceed
  the queue; that was true before this change too.

### D-075 Status ledger at submission: the `proposed` entries are accepted, D-029 is superseded by D-045

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-048, PRD 006 audit) · Changes the
  status of earlier entries only; their text stays as written
- Decision: the log's rule is "never edit history", so the statuses below are recorded here
  instead of in the old entries. Read an old entry's status through this list.
  - **Accepted on 2026-12-12**, each implemented and covered by tests or a committed eval:
    D-003, D-004, D-005, D-007, D-008, D-009, D-010, D-011, D-012, D-013, D-014, D-015, D-016,
    D-017, D-018 and D-021. Later entries refine some of them without replacing them: D-003 by
    D-036; D-005 by D-035 and D-072; D-009 by D-039; D-010's "pagination via `Link` header"
    became the `X-Next-Cursor` header (D-050, D-062); D-011 by D-064; D-012 by D-030 and D-058;
    D-017 by D-040, D-060 and D-069; D-021 by D-073.
  - **D-022 is accepted except its email clause.** UUIDv4 string ids and UTC ISO-8601 timestamps
    hold. Its "emails stored lower-cased" clause was never implemented; D-076 records what holds.
  - **D-029 is superseded by D-045.** D-045 already said it replaces D-029's rule of skipping a
    client's documents after a `409`; D-029's own status line still says accepted.
  - D-067 was never assigned. The gap in the numbering is not a lost entry.
- Why: a grader reading D-003 or D-004, the core of the search design, saw "proposed" and could
  not tell whether it shipped. Editing sixteen status lines would rewrite history, which the log
  forbids. One appended entry keeps every old entry byte for byte and gives the answer in one place.
- Alternatives: (1) Edit each old `Status:` line, as D-031 did when D-032 replaced it. That is
  the lighter habit, but this task's rule is append-only, and a bulk edit is hard to review.
  (2) Leave the statuses: misleading. (3) One supersession entry per old entry: sixteen entries
  that each say "implemented".
- Revisit if: a future change replaces one of these decisions; it then gets its own entry.

### D-076 Client emails are stored as submitted and unique on `lower(email)` (D-027 holds over D-022)

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-048, PRD 006 audit) · Supersedes: the
  email clause of D-022 · Confirms: D-027
- Decision: the email is stored and returned exactly as submitted after trimming and a syntax
  check. Uniqueness ignores case through the unique index `clients_email_lower_key` on
  `lower(email)` (`migrations/0002_clients_email_unique.sql`), so `John.Doe@x.com` after
  `john.doe@x.com` is a `409`. No lower-cased copy is stored. Search folds case and accents
  itself (`search_fold`, D-032).
- Why: D-022 (planning) said "stored lower-cased for uniqueness, returned as given". That needs
  two columns, or it loses the submitted spelling. D-027 (TASK-002) chose one column plus an
  expression index, which gives the same uniqueness with less to keep in step. The code and tests
  have followed D-027 since TASK-002; this entry makes the log agree with them.
- Alternatives: (1) A lower-cased column next to the original (D-022's wording): the same
  guarantee, more schema. (2) `citext`: one more extension (rejected in D-027). (3) Store the
  lower-cased email only: breaks "returned as submitted".
- Revisit if: emails must be matched against another system's canonical form (D-027's trigger).

### D-077 Relative links in the README and `docs/` are checked by a unit test

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-048)
- Decision: `tests/unit/test_doc_links.py` reads `README.md` and every `docs/**/*.md`, skips
  fenced code and inline code, and checks that each relative link points to an existing file. When
  the link carries an anchor into a markdown file, the anchor must be one of that file's heading
  ids, computed as GitHub does (lower case, punctuation dropped, spaces to hyphens, `-1` for a
  repeat). External URLs are not fetched. It runs in `make test`, so in CI and `make docker-test`.
- Why: reviewers navigate the submission by these links, and most of them point at decision
  headings and eval reports that later tasks add or reword. Its first runs caught a link to
  `docs/evals/README.md` before that file existed, and a D-072 anchor that misread how GitHub
  drops the dots in `2026-12-12.2`. A unit test needs no new tool and fails the existing gate.
- Alternatives: (1) `lychee` or `markdown-link-check`: thorough, but a Rust binary or an npm
  package outside the uv toolchain, and they fetch external URLs, which a hermetic lane must not
  do. (2) A separate `make check-links` target: one more command to remember, and CI would need a
  new step. (3) Check files only, not anchors: misses the most common break, a reworded heading.
- Revisit if: the docs need external link checks (run lychee on a schedule, outside the gate), or
  the docs move to a site generator with its own anchor rules.

### D-078 An index names the current eval report; reports are never rewritten

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-048)
- Decision: `docs/evals/README.md` names the current report for each evaluation and lists the
  golden-set progression from the original lexical-only baseline (`2026-12-12-search.md`) to
  today. Each task keeps committing a new, labelled report and never overwrites an older one.
  A rerun that reproduces the current report (as TASK-048's did on `def2aa7`) is noted in the
  index instead of being committed again.
- Why: `make eval` writes `<date>-search.md`, so on one day the newest-looking file name was the
  oldest result, and other docs pointed at different reports as "the latest". The before/after
  reports are evidence for decisions (D-035, D-036, D-061, D-064, D-072), so overwriting them
  would break that evidence.
- Alternatives: (1) A fixed `latest-search.md` that every run overwrites: an easy name, but it
  loses history, and every task would edit the same file. (2) Rename reports by task: breaks links
  in the decision log and development history. (3) Nothing: readers keep guessing.
- Revisit if: evals run in CI on every merge (then publish the latest run as a CI artefact).

### D-079 Search stays English-only; switch criteria by language

- Date: 2026-12-12 · Status: accepted · Source: user (owner request) + rec (TASK-050, from the
  [embedding benchmark](evals/2026-12-12-embeddings.md#multilingual-by-query-language)) · Refines
  D-021 and D-073 (no supersession)
- Decision: the only supported search language stays English. Production keeps
  `BAAI/bge-small-en-v1.5`, the `english` full-text configuration and the English concept map.
  When clients or documents arrive in another language, switch embeddings to int8
  `multilingual-e5-small` (`Xenova/multilingual-e5-small`) for the languages below, and plan the
  keyword half separately. Measured MRR on the multilingual set, full pipeline, each model at its
  best floor (bge-small 0.67, e5-small 0.80), passing queries in brackets:

  | Query language | bge-small | int8 e5-small | Switch? |
  |---|---:|---:|---|
  | Spanish (es) | 0.17 (2/7) | 0.81 (7/7) | yes, the clearest gain |
  | French (fr) | 0.20 (2/6) | 0.65 (6/6) | yes |
  | Romanian (ro) | 0.33 (3/7) | 0.58 (4/7) | yes, a moderate gain |
  | German (de) | 0.33 (3/7) | 0.50 (4/7) | yes, but e5's weakest; if German dominates, re-run the benchmark with `paraphrase-multilingual-MiniLM-L12-v2` (0.83 in German, 0.33 in Romanian) |
  | English queries over non-English documents (en) | 0.60 (4/5) | 0.60 (4/5) | no gain |
  | Chinese, Japanese, Korean, Arabic | not measured | not measured | needs its own fictional query set and eval first |

- What a model switch does **not** fix: Postgres FTS uses the `english` configuration, so
  non-English words are neither stemmed nor stop-worded, and the concept map triggers are English
  phrases (`proof of address`). Keyword and purpose matching for a new language need a
  per-language FTS configuration (`spanish`, `french`, `german`; Postgres has no built-in
  Romanian configuration, so `simple`) chosen per document or per query, and translated concept
  map triggers and evidence names. Without them a Spanish query reaches English documents only
  through embeddings.
- Steps for a switch: (1) re-run `make eval-embeddings` first, because the benchmark predates the
  D-064 document ceiling of 0.7; (2) set the semantic floor to about 0.80 (a single-point best
  floor: 0.75 passes 16 and 0.85 passes 17 golden queries); (3) register the model with fastembed's
  `add_custom_model`, as the benchmark does, since fastembed 0.9.1 does not list it, and add its
  `query: `/`passage: ` prefixes; (4) deploy and re-embed every chunk with `make reindex`;
  (5) keep the `vector(384)` column, so no migration; (6) run `make eval` on golden, held-out,
  extended and multilingual sets.
- Why: today's seed data, the brief's examples and the hosted demo are English, and the English
  model scores best where it matters (golden client top-1 1.00). The switch costs about 2× the
  peak memory (736 MB vs 363 MB), a custom model registration, a brittle floor and a golden client
  top-1 of 0.86 (`vineyard` ranks the sale agreement above Sofia Rossi). It fits Vercel (334 MB
  bundle).
- Alternatives: (1) switch now: better held-out MRR (0.94 vs 0.84) but costs above for a
  requirement nobody has. (2) `multilingual-e5-large`: best multilingual MRR (0.66) but 2.25 GB
  of model files, too big for Vercel. (3) Translate queries to English with an LLM at query time:
  a key and latency on every search, and non-deterministic ranking (D-005).
- Revisit if: non-English clients or documents appear, an advisor asks for another language, or
  fastembed lists e5-small natively.

### D-080 The Opus judge takes any reviewed query set, allowlisted by digest

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-050) · Refines D-047
- Decision: `python -m evals.judge --dataset <json>` (`make eval-judge EVAL_DATASET=…`) judges
  any query set whose file bytes match a SHA-256 in `FICTIONAL_SHA256`
  (`evals/judge/cases.py`): today golden, held-out and extended. The default stays golden. Each
  run still makes two Claude calls (search batch and summary batch), so judging three sets costs
  six calls; the summary batch is the same six fictional documents every time.
- Why: the owner wanted an independent judgement of every set, and the existing guard ("only
  reviewed fictional bytes leave the machine") should survive. A digest per reviewed file keeps
  that guard: an edited or private file is refused before any search or call.
- Alternatives: (1) accept any dataset whose clients and documents equal the golden seed: the
  query text would go out unreviewed. (2) Merge all sets into one judge run: one call, but a
  75-query batch mixes sets whose labels have different histories and makes per-set means harder
  to compare with the first judge report. (3) A flag to skip the summary batch: saves three calls
  but adds an option for a one-off; the repeated batch also showed the summary grades are stable
  (identical in all three runs).
- Revisit if: the judge needs to see more sets often (then a skip-summaries flag pays off), or the
  datasets change often enough that updating digests becomes friction.

### D-081 The playground's sample generator combines fictional pools, KYC document kinds and invented company domains

- Date: 2026-12-12 · Status: accepted · Source: owner request (TASK-051) · Refines: the
  playground generator of TASK-031 (four fixed personas, two documents, `@example.org`)
- Decision: [`sample.js`](../src/search_api/web/assets/sample.js) draws each sample from pools
  instead of fixed rows: 40 first and 40 last names (a few with accents, folded to ASCII in the
  email), 22 occupations and 16 goals for the description, 22 cities with their currency, and
  amounts in ranges per document. It draws one to five documents (random by default) from 21
  kinds grouped by the purposes `search/concept_map.py` understands: proof of address (utility,
  electricity, gas and water bills, bank statement, council tax bill, tenancy agreement),
  identity (passport, driving licence, national ID card), income (payslip, salary slip,
  employment contract, tax return), source of wealth (inheritance certificate, property sale
  agreement, RSU grant letter, share sale confirmation, pension statement) and risk profile
  (investment and KYC questionnaires). Each body names its kind and its purpose (`... Proof of
  income.`), so both a precise query and a purpose query find it. Emails are
  `first.last.<tag>@domain` or `flast.<tag>@domain`, where `<tag>` is 8 random hex characters
  from `crypto.randomUUID()`, so two samples never collide. The domain is one of 16 invented
  firms across `.com`, `.co.uk`, `.de`, `.es`, `.ch` and `.io` (`harbourlight-capital.com`,
  `alder-and-finch.co.uk`, ...) or, one sample in four, gmail.com, outlook.com or proton.me.
  The person's employer is that firm, so payslips and contracts name it. **Same company as last
  sample** reuses the last saved firm, so a domain search returns several clients. Half the
  samples get a free-text social link (`linkedin.com/in/<handle>`, sometimes an `@handle`;
  D-068), shown as plain text. A count control, **Add another** and **Re-roll documents** change
  the documents before saving (at most 5), and the hint names the writes: 1 + N of the 30 a key
  may make each hour (D-069), so a sample uses at most 6. After saving, the search box holds
  the firm's domain label (`harbourlight-capital`), or for a personal email the first document's
  purpose query, and the results list this sample's searches.
- Why: reviewers could not try domain search, varied KYC documents or clients with many
  documents with the old generator. The firm label is the email's first word after the `@`, so
  it starts a word under D-061 and scores 0.8; it is never the top-level domain, which D-061
  excludes. Compound names (place-like word plus a trade word) are unlikely to belong to a real
  company: on 2026-12-12 all 16 domains answered `NXDOMAIN` in DNS while gmail.com, proton.me
  and bbc.co.uk resolved. No email is ever sent, so a future collision would only be cosmetic.
  Bodies name the purpose words because the concept map expands purposes to evidence only
  (D-005), and a reviewer types either. The tag stays random rather than seeded so two tabs
  that happen to share a seed still never collide.
- Alternatives: (1) More fixed personas: still a short list, and no free combinations of
  documents. (2) Reserved domains (`.example`, `.test`; RFC 2606): guaranteed unused, but every
  domain would end in the same reserved TLD, unlike real advisor data, and the TLD variety the
  owner asked for would be lost. (3) Real company names: realistic, but they would put real
  brands in a shared demo. (4) Query the workspace for domains already in use: real reuse, but
  extra reads per preview under a 60-a-minute budget; the explicit checkbox is cheaper and
  predictable.
- Revisit if: one of the invented domains is registered by a real business (swap it), the
  concept map drops a purpose the generator uses (the browser check would fail), or the write
  budget changes (the hint's 30 is a constant in `app.js`).

### D-082 The generator is a pure ES module tested in Playwright with fixed seeds; no node toolchain

- Date: 2026-12-12 · Status: accepted · Source: rec (TASK-051)
- Decision: the generator moved out of `app.js` into `src/search_api/web/assets/sample.js`, an
  ES module served from the same `/playground/` folder. It takes a `random` function and has no
  DOM, network, clock or crypto. `seeded(seed)` (mulberry32) gives a reproducible sequence;
  `app.js` seeds it once from `crypto.getRandomValues` and now loads as `type="module"`, which
  the existing CSP (`default-src 'self'`) already allows. `make test-playground`
  (`scripts/playground.py`) imports the module in the page and checks 300 seeds (determinism,
  variety, every document kind and purpose, counts 1–5 and the clamp, no `example.org`, the
  write count), then saves samples covering every kind on the disposable stack and checks that
  search finds each document by its purpose and each firm client by its domain word, and drives
  the UI (count, add, re-roll, hint, prefilled search, same company, mobile width). Unit tests
  check that the module is served, that the page loads it as a module, and that neither script
  uses `innerHTML`-style sinks or `example.org`.
- Why: the repository already runs Chromium through `uv run --with playwright` against a
  disposable stack, so the browser is the JavaScript runtime it has. Testing in Chromium also
  tests the module exactly as served, and the findability check needs the real search anyway.
- Alternatives: (1) Node with a test runner (`node --test`, vitest): fast and familiar, but a
  second toolchain, a `package.json` and a CI step for one 200-line file. (2) Port the generator
  to Python and serve the samples from an endpoint: testable in pytest, but it adds an API route
  that is not part of the brief's contract. (3) Keep it inside `app.js` and test only through
  the UI: randomness would make the checks flaky or blind to variety.
- Revisit if: the playground grows more client-side logic (then a node test lane pays for
  itself), or the browser checks join CI.

### D-083 Score irrelevant and missing hits

Accepted 2026-12-12 for TASK-052. Require complete first-five results only for exhaustive labels. Allow named optional hits so an owner alongside a document does not count as noise. Treating every unlisted historical hit as irrelevant would punish valid results. Revisit as labels expand.

### D-084 Search documents by owner and purpose

Accepted 2026-12-12 for TASK-053. Resolve the longest exact, accent-insensitive name at either end of a compound query. Keep every matching owner, including a scope with no documents. Filter before keyword limits and score exact distances over the scoped inventory. Filtering a global nearest-neighbour shortlist can lose all matches. Index first and last names in migration 0011. Revisit exact distances if the 500-document demo limit grows.

### D-085 Recognize employment, wealth and property evidence

Accepted 2026-12-12 for TASK-054. Use evidence phrases and require real-estate context for sale agreements. A broad inheritance keyword admitted meeting notes about tax, even though no inheritance was documented. Keep certificates, probate and proceeds instead. The strict set exposed that error and is now a regression set. Revisit with new corpora.

### D-086 Match common occupation and verb forms

Accepted 2026-12-12 for TASK-055. Try a second full-text query with role verbs for owner, founder and manager. Keep every other word mandatory. Partial word overlap alone could return unrelated businesses. Revisit vocabulary coverage with fresh examples.

### D-087 Recover stale connections on checkout

Accepted 2026-12-12 for TASK-056. Let psycopg validate each connection before use. This costs a round trip, but a shorter idle lifetime cannot detect a server restart. Never replay a statement interrupted after checkout. Revisit if hosted checkout latency becomes material.

### D-088 Run Playwright in CI

Accepted 2026-12-12 for TASK-057. Run the same disposable-stack Playwright command locally and on GitHub Actions. Keep the job read-only on GitHub, with no deployed credentials or network calls to the hosted API. Revisit browser and model caching if CI duration becomes excessive.

### D-089 Improve long document summaries

Accepted 2026-12-12 for TASK-058. Supersedes D-037 for new extraction. Pick up to three complete sentences in source order within 300 characters, using explicit English revisions to remove stale amounts. Lead sentences missed later facts in three of six cases. A model call would add latency and send document text externally. Keep existing summaries and the optional Groq path unchanged. Revisit if fresh cases show lost context, especially partial updates or other languages. See the [offline regression report](evals/058-summaries.md).

### D-090 Explain search results and show document owners

Accepted 2026-12-12 for TASK-059. Join the client after limiting each candidate pool. This supplies a display name without a request per hit. Retain the client ID for navigation because names can collide. Show the API’s actual evidence and leave relative ranking scores inside the disclosure. Revisit the join cost if candidate pools grow.

### D-091 Review client evidence by purpose

Accepted 2026-12-12 for TASK-060. Reuse five curated phrase lists in the playground. Check the titles and contents already returned by the client document endpoint, keep short excerpts across pages and let reviewers load the next page. This avoids separate searches per purpose, cross-client matches and bulk downloads. A phrase may occur in a denial or a request for evidence. Exact phrase checks can miss paraphrases. Never infer verification. Revisit server-side aggregation if the inventory outgrows interactive review.

### D-092 Compare keyword and hybrid search

Accepted 2026-12-13 for TASK-061. Keep the hybrid default. The opt-in keyword mode skips query embedding while preserving client matching, scoped filtering and purpose expansion. Bind cursors to the selected mode. A separate comparison reads both lists on demand and spends two reads, so concurrent writes can affect the comparison. Suppress the comparison and stop benchmark runs when the API reports degraded search. Report unavailable targets separately from failures. Revisit the default using independently labelled cases if ambiguous client topics become frequent.

### D-093 Refresh reviewer demos and quick start

Accepted 2026-12-13 for TASK-062. Separate the read-only advisor review from edge cases so reviewers can try the central workflow without creating shared records. Verify that every recorded clip appears in the README. Keep longer architecture explanations in the linked guide. Revisit the walkthroughs when UI actions or example results change.

### D-094 Check search against a fresh fictional portfolio

Accepted 2026-12-13 for TASK-063. Use a disjoint portfolio with explicit negatives and exhaustive positives. Freeze labels in a separate commit and keep the first results unchanged. A query-only split still shares the development corpus. This check is synthetic and the author knows the product. Revisit with independently reviewed cases before changing thresholds.

### D-095 Benchmark larger portfolios and verify the assignment

Accepted 2026-12-13 for TASK-064. A broad ledger corpus hid the strongest match from the approximate index even with a wider search. Retry exact distances only when no unscoped semantic candidate reaches the existing 0.67 floor and at most 25,000 passages exist. The cap allows modest growth past the measured 20,018 passages while bounding work on a miss. This adds a round trip on empty semantic results. A larger inventory skips the scan completely. Revisit index build parameters and recall when typical inventories exceed this bound or when a weaker surviving match masks a stronger one. Use an isolated local database for load tests to keep shared demo data and quotas intact. See the [failure and replay](evals/064-scale.md).

### D-096 Require year evidence before ranking documents

Accepted 2026-12-13 for TASK-065. A similar filing from another year can look
convincing. Use the existing PostgreSQL text index to narrow both document channels
before the candidate limit. Require each standalone year from 1900 to 2099 in
the title or content. Generated tags and creation dates cannot supply the year.
Filtering the displayed preview would lose evidence late in a long document.
Ranking the global nearest passages first could crowd out the requested year.

Year and owner queries use exact distances within their scope. A very common year
can still be expensive. A document mentioning two periods can match either, and
an amount can look like a year. Revisit structured period fields if reviewers need
a distinction between the reporting period, issue date and references to other years.

Keep the existing concept map and embeddings. Extend narrow evidence groups
instead of lowering the similarity threshold. Generic leases can describe commercial
premises, so use residential lease phrases for address expansion and keep general
leases for direct and property searches. The [evaluation](evals/065-results.md)
records the remaining errors. Reconsider a separate search service when operational
load or relevance requirements justify maintaining another index.

### D-097 Limit typo suggestions on exact client lookups

Accepted 2026-12-13 for TASK-066. An exact email or multiword name match
suppresses clients found solely through trigram similarity. A shared surname
or company domain produced misleading suggestions. Raising the threshold for
all searches would also lose useful typo matches. Keep exact namesakes,
prefix matches, description evidence and documents. Revisit if advisors
frequently mistype one client's name as another client's exact name.
See the [comparison](requirements-review.md#exact-client-lookups).

### D-098 Record both local access modes

Accepted 2026-12-13 for TASK-067. A reviewer running `make seed` sees no Connect
button. Record that first run on a keyless database and use a separate stack with
a temporary key for the protected examples. This keeps 401 recovery reproducible
without recording hosted credentials or writing to the shared demo. Keep the
[playlist](demos/index.html) next to the MP4s so playback needs no server.
Revisit the two recording runs if the local authentication defaults change.

### D-099 Minute windows for reads and writes

Accepted 2026-12-13 for TASK-068 at the owner's request. Supersedes the hourly
write window in D-069. Keep independent per-key counters in Postgres and reset
both on the clock minute. The defaults are 60 reads and 30 writes. This lets a
reviewer resume after a burst of sample creation within a minute. The previous
hourly limit allowed fewer sustained writes. Retain the workspace document
check (D-070) and revisit the limits if storage or compute use rises.
The [deployment guide](deployment.md#set-up-a-deployment) covers the renamed setting.

### D-100 Isolate the local summary benchmark from the API

Accepted 2026-12-13 for TASK-069. Reuse D-049's prompt variants and financial
documents through a loopback Ollama client. Keep one model resident at a time
to avoid repeated loading on an 18 GiB laptop. Reverse prompt order on the
repeat and report preloading separately. Allow slow local generations to finish
and count responses over five seconds separately. Limit the comparison with the
archived GPT-OSS results to the original checks. Keep newly observed failures
as separate diagnostics. This avoids adding model downloads to reviewer setup.
Revisit a local generative option after testing on unseen documents that include
conflicting amounts and misleading tags. See the [report](evals/069-local-summaries.md).

### D-101 Offer Qwen locally and use GPT-OSS 20B for hosted uploads

Accepted 2026-12-13 for TASK-070. Supersedes the evaluation-only choice in
D-100. [ADR 0010](adr/0010-summary-profiles.md) keeps the plain Docker setup
small and prevents a failed local generation from sending text to a vendor.
Revisit the local option if slow machines frequently hit the deadline or
generated tags hurt retrieval.

### D-102 Reuse a bounded set of successful query vectors per process

Accepted 2026-12-13 for TASK-070. Paging can repeat identical BGE inference.
Store 128 vectors by default in least-recently-used order with a digest of
the exact model input as the key. Retain neither query strings nor result
lists. The database supplies fresh hits, including after writes. A shared
cache would add a service and require model versioning. A process restart
already clears this cache. Revisit the size or disable it if hit rates,
memory constraints or retention requirements warrant it.

### D-103 Add file ingestion alongside JSON

Accepted 2026-12-13 for TASK-071. [ADR 0011](adr/0011-file-imports.md)
preserves immediate JSON creation and uses the same Vercel and Neon deployment.
Pick PDFium for PDF text, hardened XML parsing for the DOCX main body, and
UTF-8 for plain text. Limit binary parsing in a separate process. Keep the
original file only during transfer and parsing. This avoids an additional
storage service. Revisit when scan recognition, original-file downloads or
higher transfer volumes become requirements.

### D-104 Checkpoint batches before publishing large files

Accepted 2026-12-13 for TASK-071. Large files can take longer than a serverless
request. The [worker](../src/search_api/uploads/jobs.py) checkpoints 32 passages
at a time under a renewable lease. A local 374,000-character text import
completed in ten batches with 319 passages. Using one transaction for publication
keeps incomplete results out of search. For long queued files, extract sentences
across sections before the final summary to cover later pages with one model call.
Revisit the routing thresholds and batch size after measuring concurrent uploads.

### D-105 Keep immediate creation for small imports and queue larger ones

Accepted 2026-12-13 for TASK-072. In the [matched import test](evals/072-imports.md),
queueing the 84-page PDF reduced acknowledgement time from 2,762 to 100 ms
locally with similar publication time. Always queueing a one-page file would
add a status check to a short operation. Keep D-104 and the existing BGE
index. Revisit the routing threshold using passage counts if medium files
frequently block users. Validate MiniLM retrieval quality on new financial
documents before considering an index rebuild for its speed advantage.

### D-106 Keep financial document synonyms specific

Accepted 2026-12-13 for TASK-073. Add remuneration slips to salary records
and treat phrases such as “proving inheritance” as a request for evidence.
Group pension statements with pension benefit and retirement benefit statements.
A year then requires matching statement evidence through the existing context
rule. A payslip mentioning a retirement contribution alone no longer qualifies
for that dated search. Avoid removing “proving” globally or tightening the vector
threshold for unrelated searches. Revisit with new portfolios if the rule misses
statements that use other terminology. See the [replay](evals/073-followup.md).

### D-107 Provide fixed PDFs alongside the random generator

Accepted 2026-12-13 for TASK-074. Three fictional files share an owner and
consistent amounts. Serve them as same-origin playground assets so reviewers
can inspect them without an API key. Fetch all three before creating records,
then use the existing multipart endpoint and status checks. Keep the random
text generator unchanged. Fixed files give predictable search terms and
exercise both processing paths without a PDF writer in production. Revisit
dynamic generation if reviewers need varied layouts or owners.

The playground bundles the [Nevis wordmark](https://www.neviswealth.com/)
and [favicon](https://cdn.neviswealth.com/assets/favicon/favicon-dark.svg)
with colors from the same site. This keeps local demos offline. The assignment
demo label distinguishes this playground from the Nevis product.

### D-108 Recognize residence checks and wage evidence

Accepted 2026-12-14 for TASK-075. Treat explicit evidence and verification phrases
for residence or residency, plus “proof of domicile”, as address requests.
Share the list of wage records between income and payroll purposes. The original
income list omitted pay stubs and some payslip variants. Keep the relationship
directional so a pay stub search stays specific. Expanding “residence” alone
would also broaden requests for residence permits. Revisit when new document
types or tax residence queries require separate evidence.

### D-109 Require stronger similarity for additional documents

Accepted 2026-12-14 for TASK-075. [ADR 0012](adr/0012-semantic-evidence.md)
updates the single cutoff in D-036. Retain 0.67 for corroboration and searches
without keyword hits. Adding another document through vectors alone requires
0.75 when lexical results exist. A [comparison](evals/075-results.md) with 0.70
still returned a permit for a household evidence query. Revisit if independent
examples show lost secondary matches or the embedding model changes.

### D-110 Show three results for the shared address example

Accepted 2026-12-14 for TASK-075. The demo can contain multiple valid bills.
Request three results and identify the March bill by title and content, as the
assignment check already does. A one-result example hid the seeded bill. Giving
one fixture a ranking bonus would bias other searches. The reviewer can also
search by the exact title. Revisit if shared uploads regularly displace the
example beyond the first three results.

### D-111 Preserve distinct evaluation results and identify repeat runs

Accepted 2026-12-14 for TASK-076. The [archive](evals/075/README.md) keeps
one JSON file for each distinct result, following D-078. Fifteen of the 28
runs repeated a result under a different label. A [manifest](evals/075/runs.json)
keeps the original labels and SHA-256 digests so readers can reconstruct and
verify every run without duplicating ranked lists. Keep hosted observations
separate from local measurements and omit credentials and deployment logs.
Revisit the format if the report schema or serialization changes.

### D-112 Reset the playground locally when the search box is cleared

Accepted 2026-12-14 for TASK-077. Clearing the field restores the existing
examples immediately and cancels outstanding search or comparison reads.
Waiting for another submission left the previous query visible. Fetching
on each edit would spend extra reads and change the explicit search flow.
Keep the selected type and the detail panel in place. Enter on an empty
field stays local. Explicitly submitting spaces still demonstrates the
API's 422 response.

A type change refreshes the displayed query from page one only if the
field still holds that query. Otherwise preserve the draft without sending
it. This costs a read per filter change and avoids showing documents under
a Clients filter. If a new search fails, keep its text for retry and remove
unrelated hits. On pagination, move focus to the results because a short
last page can otherwise appear entirely above the viewport. Revisit if the
playground adds search as you type.

### D-113 Replace pending searches and preserve the result list on mobile

Accepted 2026-12-14 for TASK-078. A new search can interrupt a pending
search, page change or comparison. The browser cancels the old request and
only the current operation can restore the controls. Waiting for the first
request used to discard the next submission. The server may still finish a
cancelled read. Writes and authentication keep their existing protection
against overlapping submissions.

Keep the submitted query visible and flag edits until the user submits or
reverts them. Use the response length and next cursor to label the page.
A total would require additional work across the ranked result set. On
mobile, keep the list mounted and return focus and scroll position to the
selected row. Refetching could change the order and lose expanded evidence.
Revisit if the API adds totals or the playground introduces separate routes
for record details.

### D-114 Filter document search by the selected client’s UUID

Accepted 2026-12-15 for TASK-080. A name can refer to multiple clients.
Reuse the existing owner filter before keyword and vector candidate limits.
Filtering a global result page in the browser could hide a relevant document
outside that page. With an explicit UUID, names in the query are document
text. Bind the cursor to the UUID even when the visible results coincide.
An unknown UUID gives an empty result without an extra lookup. This filter
provides no access control. Revisit when adding per-advisor permissions.

### D-115 Cite passages in extracted PDF text

Accepted 2026-12-15 for TASK-081. Save the character offset of each PDF page,
including blanks, in the same transaction as the import job or document.
Newlines alone cannot distinguish a page from a line. Keeping original files
would change retention and storage requirements. Reconstructing page numbers
from the old extracted text would be unreliable.

Use an exact phrase when possible. For stemmed or separated words, choose a
page with the most distinct highlighted words and center on the least frequent
one. A semantic citation starts at the winning chunk’s first word. Limit each
excerpt to a single page. Count Unicode code points so the browser can verify
the excerpt against the stored text before highlighting it.

One extra query streams only the requested PDF hits after ranking. This keeps
full text out of the candidate lists and the API response. Revisit storing
passage positions alongside the index if large PDF result pages make that read
expensive, or if reviewers need a rendered file with original layout.

### D-116 Build meeting prep from the open client’s documents

Accepted 2026-12-15 for TASK-082. Reuse the profile’s document pages, client
identity and five reviewed evidence categories. A separate summary endpoint
would introduce another representation to keep in sync. Generating meeting
notes with a model would add latency and send client data for another round
of processing. This read-only view works with local and hosted summaries.

Flag possible gaps only after the last page. Show a short selection of dates
and currency amounts from the original text or title, without interpreting
a figure as a current balance. Keep the matching field, offset and literal
value. Fetch the source on demand and check the value before highlighting it.
Browser string indices stay local to this view. PDF search offsets continue
to use the API’s Unicode code point convention. Revisit if advisors need
exhaustive extraction, validated deadlines or a shared report.

### D-117 Use two fictional namesakes to demonstrate client selection

Create two Alex Reed profiles with different emails and utility bills on
the disposable demo stack. Share the setup and cleanup between the browser
test and the recording. The same query must exclude the other client’s
bill in both modes, then include it after the filter is cleared.

The standard seed has clients with a shared surname. Adding two identical
full names there would change the ranking examples for every reviewer.
Keep these records local to the scenario. Revisit if the shared evaluation
dataset needs a permanent same-name case.

### D-118 Publish the walkthroughs as static files

The reviewer can watch the same captioned clips online or from a checkout.
Package only the committed player and MP4s. Vercel serves the static files
without a key, so seeking through a recording spends no API read budget.
Keeping videos out of FastAPI also avoids using a function for each range
request. The recordings use fictional data on disposable stacks.

A link to a GitHub file can require a separate download. A second video host
would need its own publishing process. Revisit this choice if media size or
bandwidth makes bundling the playlist with each release impractical.
