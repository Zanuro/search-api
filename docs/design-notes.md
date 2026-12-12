# Design notes

Design decisions and their rationale, linked to the PRD/task that made them. Decisions with lasting
architectural weight also get an ADR in [`adr/`](adr/).

## TASK-001 — tracer: `POST /clients` → Postgres (PRD 001)

- **Service mints ids and timestamps** (`uuid4`, `datetime.now(UTC)`) rather than column defaults,
  so the in-memory and Postgres repositories store identical values and the contract suite can
  compare whole `Client` objects (D-022).
- **Unique email is not in `0001_init`.** A unique index without the `409` mapping would turn a
  duplicate into an unhandled `500`; TASK-002 adds the case-insensitive index in its own migration
  together with the `409` problem.
- **problem+json starts here for the two failure paths the tracer introduces**: `422` for an
  invalid/missing/unparseable body (with `errors[]`) and `503` for `DatabaseUnavailable`.
  The Postgres adapter turns `psycopg.OperationalError` (which includes `PoolTimeout`) into
  `DatabaseUnavailable`; the log line names only the exception class (no row data, no URL).
- **Pool opens without waiting** for Postgres, so the API starts while the database is down and
  answers `503` until it comes back. Connections are **not** checked on checkout: `make_pool`
  passes no `check=` callback (corrected in TASK-048; this note used to say they were). So the
  first request to borrow a connection that died while idle (Neon scaling to zero, a Postgres
  restart) gets a `503`. psycopg_pool then discards the closed connection and opens a new one,
  and the next request succeeds. Adding `check=AsyncConnectionPool.check_connection` would cost
  one round trip per borrow; it is logged in `.agents/refactor-backlog.md`.
- **`SEARCH_API_DATABASE_URL` is a `SecretStr`** (it carries the password); the migrate CLI's
  "database unreachable" message never prints it (tested).
- **Migrations**: `migrations/NNNN_name.sql`, one transaction per file, ledger row in the same
  transaction, so a failing file leaves neither a half-applied schema nor a ledger entry. File
  reading happens in the sync CLI before the event loop starts (async discipline).
  `MIGRATIONS_DIR` resolves relative to the source tree (editable install, as in the Docker
  image); a wheel install would need the directory passed explicitly.
- **Repository contract suite** (`tests/contracts/client_repository.py`) is subclassed in both
  lanes, so the Fake and the SQL adapter are held to the same behaviour (D-015).

## TASK-002 — client validation, problem+json errors, `GET /clients/{id}`, `/health` (PRD 001)

- **Field rules live on the domain model** (`domain/clients.py`, `Annotated` types): names are
  trimmed then 1–100 chars, `email` per D-027, `description` ≤ 2,000, `social_links` ≤ 10 http(s)
  URLs. Links are validated with Pydantic's `HttpUrl` but kept as submitted (it would add a
  trailing `/`). Custom checks raise `PydanticCustomError`, so `errors[].message` reads
  "Not a valid email address: …" rather than "Value error, …".
- **Malformed id = unknown id.** `GET /clients/{id}` takes the id as `str`; `ClientService.get`
  parses it and raises `ClientNotFound` for both cases, so a typo'd id is a `404`, not a `422`
  (PRD contract). TASK-003 reuses `ClientService.get` for `/clients/{id}/documents`.
- **The duplicate check trusts the database.** The Postgres adapter maps `UniqueViolation` to
  `DuplicateEmail` only when the violated constraint is `clients_email_lower_key`; any other
  unique violation (e.g. a primary-key bug) stays unexpected → `500`. No check-then-insert race.
- **One error shape, including the framework's own.** Starlette `HTTPException`s (unknown route
  `404`, wrong method `405`) are reshaped into problem+json, keeping headers such as `Allow`.
  Unexpected exceptions get a generic `500` body; the handler logs one labelled line (exception
  class, method, path) and Starlette re-raises so uvicorn logs the traceback once — never sent to
  the client.
- **`/health` goes through a `DatabaseProbe` port** (`db/health.py`): `PostgresDatabaseProbe` runs
  `SELECT 1` on a pooled connection; `InMemoryDatabaseProbe` (fakes mode) always passes; tests
  inject a down probe. A failure is the same `DatabaseUnavailable` → `503` problem as everywhere
  else. The pooled-connection helper moved to `db/pool.py` so the repository and the probe share
  one `OperationalError` → `DatabaseUnavailable` mapping.
- **Migration `0002` fails loudly on existing duplicates** (labelled migrate error, API does not
  start). Only local dev data existed; dedupe by hand before migrating if it ever happens.
- **Deferred to TASK-004:** OpenAPI still advertises FastAPI's `HTTPValidationError` for `422` and
  does not list the `404`/`409`/`503` problem responses.

## TASK-003 — documents create/read (PRD 001)

- **A `documents/` slice mirrors `clients/`**: `DocumentRepository` Protocol (`add`, `get`,
  `list_for_client`), in-memory and Postgres adapters held to one contract suite
  (`tests/contracts/document_repository.py`), `DocumentService`, `web/documents.py` router.
- **The in-memory Fake enforces the foreign key** by asking the `ClientRepository` it is built
  with, so the unit lane rejects orphans exactly like Postgres (contract test
  `…unknown_client_is_rejected_and_not_stored`). Postgres maps `ForeignKeyViolation` only for
  `documents_client_id_fkey`; any other violation (e.g. a duplicate primary key) stays a `500`.
- **List order is `created_at DESC, id DESC`** in SQL and in the Fake (UUID byte order matches
  Postgres' uuid comparison), so equal timestamps still list deterministically. Index
  `documents_client_created_idx (client_id, created_at DESC, id DESC)` serves it.
- **Field rules (D-028):** title trimmed 1–300; content non-blank ≤ 100,000, kept verbatim.
- **`create_app` takes a `DocumentService`.** Unit tests that swap one Fake build the app through
  `tests/unit/wiring.py::make_app`, which wires the rest in-memory.
- **No new error type for the client**: a missing client on any document endpoint is the existing
  `ClientNotFound` → `404 Client not found`; a missing document is `DocumentNotFound` →
  `404 Document not found`.

## TASK-004 — API docs and seed (PRD 001)

- **`Problem` constants** (`CLIENT_NOT_FOUND`, `DUPLICATE_EMAIL`, … in `web/problems.py`, frozen)
  are used by both the exception handlers and the OpenAPI examples. `422` bodies are
  `INVALID_REQUEST.model_copy(update={"errors": …})`.
- **OpenAPI helpers** (`web/openapi.py`): `problem_responses(*problems)`,
  `success_response(status, description, example)`, `request_examples(name, value)`; routers list
  their own statuses explicitly so a reader sees each endpoint's contract next to it. The pure
  `finalize_openapi(document)` is the only place that reshapes FastAPI's output (D-030).
- **The seed's port is `httpx.AsyncClient`**: production passes a client with a base URL; unit
  tests pass one over `httpx.ASGITransport` to the real app with in-memory adapters (the strongest
  Fake: the real API), and `httpx.MockTransport` for connection errors, `503` and malformed `201`
  bodies. No hand-written HTTP Protocol: the transport is already the seam.
- **`httpx` is now a runtime dependency** (the seed runs inside the runtime image).
- **Seed output is keys and ids only** — no emails or document text, so it is safe to paste.

## TASK-005 — PRD 001 regression gate

- **`make migrate` failure log = primary message + SQLSTATE.** `str(psycopg.Error)` includes the
  server's `DETAIL` line, which can quote row values (`Key (lower(email))=(…) is duplicated`).
  The runner logs `exc.diag.message_primary` and `exc.sqlstate`, enough to find the failing
  statement without customer data in the log.

## TASK-006 — client search tracer (PRD 002)

- **Validated query type.** `domain/search.py::SearchText` runs the normaliser in a Pydantic
  `AfterValidator`, so `q` errors come out of the existing `RequestValidationError` handler as
  `422` problem+json with `field: "q"`; the service only ever sees normalised text.
- **Matching lives twice, one contract.** The in-memory Fake (`search/in_memory.py`, Python
  `lower()`) and the SQL (`search/postgres.py`, `ILIKE`) implement the same matching; the shared
  suite `tests/contracts/client_candidates.py` pins it, including literal `%`/`_`/`\` and SQL-ish
  text. `InMemoryClientRepository.list_all()` is a Fake-only helper the in-memory search scans.
- **No migration yet.** The tracer scans `clients` (8 rows in the demo); TASK-007 adds normalised
  columns with trigram GIN indexes, which the escaped-`ILIKE` form can use.
- **Response model is `list[ClientHit]`.** TASK-008 turns it into a discriminated union with the
  document hit; the `type` literal is already in the schema.

## TASK-007 — client ranking quality (PRD 002)

- **Signals in, tier out.** Adapters only *measure* (`MatchSignals`: exact, fields holding a term,
  all terms present, name/email trigram hit, similarity, description hit); `search/matching.py`
  decides tier and `matched_fields`; `search/ranker.py` maps tier → score. The SQL `ORDER BY`
  mirrors `TIER_ORDER` only so that the capped pool keeps the strongest matches.
- **Query folded by Postgres.** The adapter runs `SELECT search_fold(q), set_config(
  'pg_trgm.similarity_threshold', '0.3', true)` first (one transaction), then binds the folded
  query, its escaped `LIKE` patterns and the longest pattern as the index "anchor" as constants,
  so every WHERE branch can use its GIN index (`LIKE ALL (array)` alone cannot).
- **Fake gaps (documented in `search/in_memory.py`).** NFKD folding instead of `unaccent` (`ø`,
  `ß` differ), exact description words (no stemming, no stop words). The contract suite only pins
  behaviour both share; stemming is a db-lane-only expectation.
- **Blank query → `[]`** in both adapters (the service already filters it; without the guard the
  Fake's `all([])` matched every client and Postgres had no anchor).
- **EXPLAIN** needs `VACUUM` after a bulk load: until the GIN pending list is flushed the planner
  prices the trigram indexes above a seq scan (130 ms vs 0.1 ms on 20k rows).

## TASK-009 — search eval harness (PRD 002)

- **Harness in `src/`, data in `evals/`.** `search_api/evals/` is typed and linted like the API
  (pure `metrics`, I/O in `runner`/`report`/`__main__`); `evals/datasets/` keeps only the JSON.
  (Superseded by TASK-036, D-059: the harness moved to the top-level `evals/` package.)
- **`limit=100` per query**, so a relevant item at rank 25 still shows its rank instead of `—`;
  the JSON keeps the top 10 keys, the markdown table the top 5.
- **Unknown hits** (an id the seed did not create) appear as `unknown:<id>` rather than being
  dropped, so a leak from another fixture is visible in the report; a fresh database means none.
- **Same-day re-runs overwrite** `<date>-search.*`; commit the report you want to keep (label it
  with `EVAL_LABEL`). `SCOPE_TARGETS` in `evals/report.py` mirrors `docs/SCOPE.md` by hand.
- **CLI tests on real Postgres** call `main()` in a thread (`asyncio.to_thread`): it owns an
  event loop via `asyncio.run`.

## TASK-010 — concept-map query expansion (PRD 002, D-035)

- **Map as code, not a table.** `CONCEPTS` is a tuple of frozen dataclasses with a dated
  `CONCEPT_MAP_VERSION`; tests pin that phrases are written folded, every trigger belongs to one
  concept and evidence never expands back. Changing it is a reviewed diff plus `make eval`.
- **No stop words in phrases.** Postgres drops them from `phraseto_tsquery` (`will` would vanish,
  `last will` would match any `last`); the Fake keeps them. `of` inside a phrase is fine on both
  sides (`certificate of inheritance` → `certif <2> inherit`).
- **Context is the query text minus the trigger words, as typed** (`john.doe@x.com` stays one
  token), so Postgres parses it exactly like the original query. An empty context skips
  `plainto_tsquery('')` (it would raise a NOTICE and add nothing).
- **Snippet marks are lexeme-level.** `ts_headline` marks every word of the query and of every
  expansion, so `Water and gas invoice` shows `<mark>Water</mark>` from the unmatched `water
  bill`. `matched_terms` is the exact list; the snippet is a visual cue.
- **Fake vs Postgres**: same contract suite (phrase adjacency, context, half weight, more
  evidence first, odd context as plain words); the Fake ranks by word counts, Postgres by
  `ts_rank`, so only orderings with a clear margin are asserted.
- **Report naming**: same-day `make eval` would overwrite the committed baseline, so this run is
  saved as `docs/evals/2026-12-12-search-concept-map.*` with a hand-written before/after section.

## TASK-011 — semantic retrieval (PRD 002, D-036)

- The factory shares one lazily loaded model across writes and queries. A worker thread
  loads it under a lock and runs inference. A valid batch has one finite, 384-dimensional
  unit vector per input. A failed batch returns a sanitised 503 before the insert.
- Migration `0007` adds a cascading chunk table and cosine HNSW index. A successful insert
  commits all chunks and the document together. Reindexing replaces one document's chunks
  per transaction, so retrying is safe. `make reindex` uses the running Compose image and its
  model. With local uvicorn, use `uv run python -m search_api.reindex`.
- Only the real-model lanes need weights. The database lane selects deterministic unit
  vectors via `SEARCH_API_USE_FAKE_EMBEDDINGS=true`. Shared repository tests exercise
  nearest-chunk selection with known vectors. Use `make test-integration` for full inference.
- Superseding TASK-009's overwrite behaviour, same-day reports get a numeric suffix starting
  at `-2`. The committed pair has the descriptive suffix `-hybrid`.

## TASK-012 — PRD 002 regression

[ADR 0001](adr/0001-hybrid-document-search.md) records the existing D-036 ranking rules.
The README examples keep every hit in order and omit fields, including generated IDs
and timestamps. Use `limit=1` to reproduce the single-hit examples for a typo and proof
of address. The [final report](evals/2026-12-12-search-prd-002.md) separates warm HTTP
timings from the in-process ranking evaluation.

## TASK-013 — offline summaries (PRD 003, D-037)

[ADR 0002](adr/0002-summaries-at-ingest.md) records the ingest decision. A period,
question mark or exclamation mark followed by whitespace ends a sentence. This keeps
amounts like €1.25 intact. Migration 0008 examines 301 normalized characters to detect
an overlong sentence. It spells out Python's whitespace set because Postgres can
classify a nonbreaking space differently. The upgrade test compares both extractors.
Search projects the stored summary alongside its existing preview and highlight.
Neither summary text nor tags affect ranking in this slice.

## TASK-014 — Groq summaries (PRD 003, D-038)

One HTTP client shares the app's lifespan with the Postgres pool. The adapter validates both
the chat envelope and the JSON object in its first message, rejecting NUL before Postgres
could reject the write. Only a fixed reason or HTTP status reaches the fallback log.
The summarizer receives only content. Its input limit leaves stored content untouched.

The in-memory app, database test target and ranking evaluation stay offline for summaries,
even when the API has a key. The integration lane opts into Groq for two selected examples.
Tags remain empty until the enrichment experiment in TASK-015.

## TASK-015 — Searchable type and purpose tags (PRD 003, D-039)

Lowercase before checking the length because a Unicode letter such as İ expands during
conversion. A NUL, an empty tag or an invalid list discards the entire completion before
storage. The extractor continues to supply an empty list.

Migration 0009 changes the generated expression in Postgres 17, retaining the GIN index.
A function restricted to text arrays makes the join immutable. Inserting a stop word before
each tag leaves a positional gap without indexing another word. That keeps adjacent-word
evidence phrases like “utility bill” inside one tag. The in-memory adapter uses a blank
token for the same gap. The text shown in snippets uses the original tags.

An initial burst of uploads hit HTTP 429 on five fixtures. The optional evaluator now
waits six seconds before each document and verifies coverage from the create responses.
The API still makes one request with the original deadline. The [comparison](evals/2026-12-12-search-tags.md)
uses real embeddings for both runs.

## TASK-016 — Simulating a Groq outage

[ADR 0003](adr/0003-groq-summaries.md) calls for local extraction if the request fails.
The adapter uses a fixed URL. To exercise the network error path, recreate the Compose
API with a dummy key and a temporary `extra_hosts: ["api.groq.com:127.0.0.1"]` override
on the `api` service. Confirm the log says `summary network error, using extractive fallback`
after upload. This distinguishes a failed request from starting without a key.

## TASK-018 — Reviewer keys (PRD 004, D-040)

(TASK-037: the route wrapper below is replaced by one ASGI middleware, see D-060.)

FastAPI decodes JSON before solving dependencies. For routes with bodies a route wrapper
runs the same key check before decoding, so even malformed JSON receives the 401 challenge
without a valid key. After authentication the normal validation errors apply.
The router dependency declares the header for Swagger. Without keys the router omits
both the dependency and the 401 response from OpenAPI.

The app keeps the configured keys in secret fields and compares fixed-size SHA-256
digests with `hmac.compare_digest` for every candidate. A rejection logs a single fixed
message. A malformed key list stops startup with the setting name alone.
Seeding sends a key only to loopback addresses, localhost and the Compose API service.
The evaluator sends it in process. Custom remote seed URLs receive no server credentials.

## TASK-017 — Model files in the deployment (PRD 004, D-041)

Stage the five [snapshot files](deployment.md#repeat-the-comparison) as ordinary
files. The Hugging Face cache stores symlinks into a separate blob directory.
Passing the staged folder as `specific_model_path` with `local_files_only=True`
worked with an empty writable cache and with `HF_HUB_OFFLINE=1` locally.

## TASK-019 — Production release (PRD 004, D-042)

The upload starts with a Git archive of the entry point, runtime package and Vercel
configuration. Staging moves the package to the import root beside the pinned
model. `uv export --locked` supplies runtime requirements. The script checks the
five snapshot hashes and the assigned production alias. Seeding uses the app's
lifespan and ASGI transport, keeping the reviewer key out of fixture writes.

## TASK-020 — Submission verification (PRD 004, D-043)

The [examples](examples.md) omit variable fields such as generated IDs.
Replay checks compare every displayed value, array length, result order and HTTP
status. The [live tests](../tests/live/test_smoke.py) separately exercise the key
challenge. [Local launch settings](../tests/unit/test_deployment.py) suppress
Uvicorn access logs because a search URL can contain a client's email.

## TASK-021 — Hosted search checks (PRD 005, D-044)

The [checks](../tests/live/checks.py) take an HTTPX client so a mock transport can
supply errors and redirects without network access. The response models keep the
wire summaries intact for exact comparison. Only a validated UUID enters the
document path. Each GET sets a 60-second timeout and disables redirect following.

A pytest failure raised while handling a validation exception can print the original
payload even with `pytrace=False`. Leave the handler before failing and disable
HTTPX request logging in the live command. A [regression test](../tests/unit/test_live_checks.py)
runs a deliberately malformed response through pytest with local variables and
INFO logging enabled.

## TASK-022 — Resume interrupted seeding (PRD 005, D-045)

The [seed operation](../src/search_api/seed.py) keeps comparisons separate from HTTP
and validates API responses with the existing models. A full email match narrows
search results. The submitted spelling, names, description and social links must all
agree. Missing response fields cannot stand in for null or empty fixture values.
An owned document matching only the title or only the content requires inspection.
A document matching neither stays untouched.

The report now maps existing fixtures to their original IDs. This replaces the
old skip message and absent ID tested under D-029. Counts track actual creations
separately. The evaluation runner rejects the first client conflict before any
attempt to fill its documents. The eval tests now use the in-memory API for seed
responses so malformed search and missing tag tests still exercise those failures.

Custom dataset keys use letters, digits, underscores, dots or hyphens and must be
unique across clients and documents. The loader rejects repeated client emails
and repeated titles or bodies within one owner. Diagnostics identify fixtures
without printing request URLs, response text or transport exception details.

## TASK-023 — Local release recovery (PRD 005, D-046)

[The drill](../tests/recovery.py) represents deployments as three instances of
the same runtime image with different disposable credentials. The alias selects
the HTTP client destination. Its recovery check compares the candidate's declared
migration list with the database ledger and probes each key generation. Production
would also need an independent review of read and write compatibility.

A changed copy of the input causes a real conflict after the first owner's writes
commit. Restoring the original fixture file leaves the database untouched until
the retry. Full-row digests include IDs, timestamps, summaries and chunk vectors.
The isolated network shares the image's read-only model cache for in-process
seeding. The drill never calls the deployment script or a hosting API.

## TASK-025 — Advisory evaluations (D-047)

[The CLI](../evals/judge/__main__.py) checks a SHA-256 digest before parsing
the same bytes. Review changes to the fictional corpus and queries before updating
`FICTIONAL_SHA256`. Only fixture keys from the fresh search run can enter a batch. Case
numbers replace query IDs that could reveal the intended answer. The judge sees each full
source even if the generator input limit truncates it.

Positive and negative controls use the same schema as candidates. Each dimension must score
2 on the positive case and 0 on the negative case. Check exact case coverage before matching
returned scores by number. Keep both controls out of the arithmetic means. Extractive
summaries have no tag dimension even though the generation controls test tag grading.

## TASK-040 — Scripted search Fakes (D-063)

- **Supersedes "Matching lives twice, one contract" (TASK-006) and "Fake gaps" (TASK-007).** The
  search Fakes no longer measure `MatchSignals`; the client Fake's substring fallback only reuses
  `to_candidate` so the tier rules stay in one place.
- **`script()` takes precedence; everything else is a substring match.** Unit tests that only need
  "the obvious row is found" (auth, paging, delete, seed) keep using the fallback through fakes
  mode; tests about search results script their candidates, usually from the JSON the API
  returned at create (`Client.model_validate(body)`), because a candidate needs the stored id.
- **The `script` hook lives on the contract class.** Postgres's override does nothing, so the
  shared ordering tests read the same in both lanes. The unit override asserts the adapter is the
  Fake, which keeps `ty` happy about the Protocol-typed parameter.
- **Fakes-mode highlights are plain text** (title and content, cut at 300 characters); `<mark>`
  snippets come from `ts_headline` only.
