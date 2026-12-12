# search-api

Search API across **clients** and **clients' documents** for wealth advisors (Nevis home
assignment). Find a client by a fragment of name, email or company (`NevisWealth` →
`john.doe@neviswealth.com`) and documents by what they are for (`address proof` → a utility bill).

**[Open the deployed API](https://zanuro-search-api.vercel.app/docs)** and click **Authorize** with the privately supplied key. Try the [search examples](#examples).
Follow the [demo paths](docs/demo.md) for happy paths, failures and edge cases. All 18 golden queries passed on Vercel.
Both examples from the brief ranked first.

[Open the playground](https://zanuro-search-api.vercel.app/) to generate fictional records, search and inspect responses. See the [walkthrough](docs/demo.md).

## Deploy and reviewer access

Request a key privately from the project owner. The [live demo](https://zanuro-search-api.vercel.app/docs)
uses extractive summaries and one shared workspace. **Use fictional data only.** Every key
can read and add records. Hosting providers and browsers may retain search URLs.
[Health](https://zanuro-search-api.vercel.app/health) and documentation are public.
For your own deployment, follow the [Vercel and Neon setup](docs/deployment.md)
before running `make deploy` from a clean checkout.

| Read this | For |
|---|---|
| [`docs/assignment/README.md`](docs/assignment/README.md) | The brief (paraphrased) and its API sketch |
| [`docs/api.md`](docs/api.md) | API reference: endpoints, fields, status codes, errors, curl examples |
| [`docs/SCOPE.md`](docs/SCOPE.md) | Requirement checklist R1–R13, quality targets, assumptions, cut order |
| [`docs/decision-log.md`](docs/decision-log.md) | **Every decision with its why, alternatives and revisit trigger** |
| [`docs/architecture.md`](docs/architecture.md) | Components, data model, search pipeline |
| [`docs/spikes/`](docs/spikes/) | Evidence: embedding-model test, Postgres vs Elasticsearch/OpenSearch |
| [Requirements review](docs/requirements-review.md) | Assignment evidence, compatibility notes and interrupted seed reproduction |
| [Reviewer demo reliability](.prds/005-hosting-reliability.md) | Four completed follow-ups covering hosted checks, interrupted imports, release recovery and regression |

## Stack

FastAPI (Python 3.12) · Postgres (17 locally, 18 on Neon) with `pg_trgm`, full-text search and `pgvector` · local
embeddings (fastembed `BAAI/bge-small-en-v1.5`) · hybrid ranking (lexical + wealth/KYC concept map +
semantic, fused with RRF) · optional summaries via an open model on Groq (`openai/gpt-oss-20b`) with
an offline fallback · Docker Compose · Vercel + Neon with a reviewer API key.

**API 0.2 change** · Document lists now default to 20 items. Follow `X-Next-Cursor` until absent on both list and search requests. See [limits and examples](docs/api.md#pagination). Check the deployed version in `/openapi.json` before using cursors.

## Quick start

Needs Docker with Compose and `make`. No `.env`, keys or local Python required.

```bash
git clone https://github.com/Zanuro/search-api.git && cd search-api
make up      # build + start Postgres and the API on localhost:8000 (migrates on start)
make seed    # load 8 demo clients + 18 documents through the API; prints fixture key → id
```

The runtime image downloads bge-small once at build time. After the build the model works
offline. **Upgrading an existing database?** Run `make reindex` after `make up` to embed
previously stored documents. Repeat after changing models or chunking. New documents are
indexed on creation. Migration `0008` fills in summaries automatically on `make up`.
New uploads also get a summary, up to three leading sentences, with no API key.

```bash
curl -G --data-urlencode "q=employee shares vesting" localhost:8000/search  # RSU grant letter
```

Then open **http://localhost:8000/docs** (Swagger UI: every endpoint, example and error) or read
[`docs/api.md`](docs/api.md) (Markdown reference with curl examples). `make down` stops
the stack and keeps the data.

If a seed is interrupted, rerun `make seed` with one importer at a time. It checks each
owner and document, adds missing fixtures and reports created and existing counts.
A complete retry creates zero rows. On a conflict, [inspect the named fixture](docs/deployment.md#release-and-rotate)
before retrying.

Run the [search examples](#examples) before adding your own data. These optional
write examples change the results of subsequent searches.

```bash
curl localhost:8000/health
curl -i --json '{"first_name":"Ada","last_name":"Lovelace","email":"ada@example.org"}' \
  localhost:8000/clients  # 201 with Location and the client id
# Copy the id from the response into CLIENT_ID before continuing.
CLIENT_ID='replace-with-the-client-id'
curl -i "localhost:8000/clients/$CLIENT_ID"
curl -i --json '{"title":"Utility bill","content":"Electricity bill for 12 Harbour Road."}' \
  "localhost:8000/clients/$CLIENT_ID/documents"
curl "localhost:8000/clients/$CLIENT_ID/documents"  # newest first
make db-psql        # select * from clients; select * from documents;
```

Bodies must be JSON with `Content-Type: application/json` (`curl --json`, or `-H` with `-d`; D-026).

## API

| Request | Result |
|---|---|
| `POST /clients` | `201` with the client and a `Location` header. Duplicate email returns `409`. |
| `POST /clients/{client_id}/documents` | `201` with the indexed document and its summary. Unknown client returns `404`. |
| `DELETE /documents/{document_id}` | `204` removes one document and its search entries. |
| `DELETE /clients/{client_id}` | `204` removes the client **and all their documents**. |
| `GET /search?q=…` | `200` with ranked clients and documents. Filter by `type` or cap results with `limit`. Blank queries return `422`. |

**API 0.3** adds [permanent deletion](docs/api.md#permanent-deletion-in-api-03). Every configured key can delete records in this shared workspace. Unknown and previously deleted IDs return `404`. Test with `make test-e2e-local`.

See [all operations and error bodies](docs/api.md) or the [live schema](https://zanuro-search-api.vercel.app/openapi.json).

### Optional API keys

By default the local API accepts requests without credentials. To try reviewer access locally,
generate a disposable key and keep it in your shell for the demo.

```bash
export SEARCH_API_API_KEYS="$(openssl rand -hex 32)"
make seed
curl -i 'localhost:8000/search?q=NevisWealth'  # 401
printf 'X-API-Key: %s\n' "$SEARCH_API_API_KEYS" | curl -H @- 'localhost:8000/search?q=NevisWealth'
```

Open [Swagger UI](http://localhost:8000/docs), choose **Authorize**, enter the key and
try `GET /search`. The client, document and search operations require one key. Health and
documentation stay public. To return to open access, unset `SEARCH_API_API_KEYS` in your
shell, clear it in `.env` if present and run `make up`.

For rotation, list both keys in `SEARCH_API_API_KEYS` separated by a comma. Send one key
per request. Use printable ASCII without spaces or commas in each key. The local seed and
evaluation clients use the first key. Keep credentials out of URLs and version control.
The optional Groq key below serves a separate purpose.

## Optional Groq summaries

With no Groq key, a new document returns `"summary_source": "extractive"`. To try the open model,
set `SEARCH_API_GROQ_API_KEY` in your local `.env`, run `make up` and upload a new document
using the [document example](docs/api.md#post-clientsclient_iddocuments--add-a-document).
A successful completion returns `"summary_source": "llm"` and short type and purpose tags.
For example, a utility bill can carry `["utility bill", "proof of address"]`. Search includes
`tags` in `matched_fields` when they match. Without a key, on timeout, or on an HTTP error or
invalid response, uploads return 201 with an extractive summary and empty tags. Existing
documents keep their stored summaries and tags.

**With a Groq key, uploads including `make seed` send document text to Groq.** This includes any
personal data in that text. The API omits the title and client record. Default settings
in [`.env.example`](.env.example) use `SEARCH_API_SUMMARY_MODEL=openai/gpt-oss-20b`, a
`SEARCH_API_SUMMARY_TIMEOUT_S` of 5 seconds and the first `SEARCH_API_SUMMARY_MAX_INPUT_CHARS`
(12,000 characters). Check important facts against the original, especially for longer documents.

## Examples

These nine response excerpts come from the [deployed API](https://zanuro-search-api.vercel.app/docs)
on 2026-12-12. They preserve result order and all values shown. Only the last request
returns an error. For the complete field list see the [API reference](docs/api.md).

Run the commands as written after `make seed` on a fresh local stack with no keys.
To replay them online, enter the same query parameters in Swagger after **Authorize**.
For curl, supply the reviewer key in `SEARCH_API_LIVE_KEY` through your environment
and pass the header via standard input. For example, to find John Doe, run

```bash
printf 'X-API-Key: %s\n' "$SEARCH_API_LIVE_KEY" | \
  curl -H @- 'https://zanuro-search-api.vercel.app/search?q=NevisWealth'
```

### Find a client by company

```bash
curl 'http://localhost:8000/search?q=NevisWealth'
```
```json
[{
  "type": "client", "score": 0.8, "matched_fields": ["email"],
  "client": {"first_name": "John", "last_name": "Doe", "email": "john.doe@neviswealth.com"}
}]
```

### Find proof of address

The top result shows which evidence matched the request. Remove `limit=1` to see all four.

```bash
curl 'http://localhost:8000/search?q=address+proof&limit=1'
```
```json
[{
  "type": "document", "matched_terms": ["utility bill", "electricity bill"],
  "document": {
    "title": "Electricity bill March 2024",
    "summary": "Con Edison electricity utility bill for the service address 12 Main Street, New York, NY. Billing period 1 March 2024 to 31 March 2024. Amount due $84.20 by 20 April 2024."
  }
}]
```

### Try a typo

```bash
curl 'http://localhost:8000/search?q=Jon+Doe&limit=1'
```
```json
[{"type": "client", "score": 0.609090912, "client": {"first_name": "John", "last_name": "Doe"}}]
```

### Omit accents

```bash
curl 'http://localhost:8000/search?q=maria+garcia'
```
```json
[{"type": "client", "score": 1.0, "client": {"first_name": "María", "last_name": "García"}}]
```

### Paraphrase a document

Semantic search finds the grant even though the document never says “employee”.
A semantic match alone leaves `matched_terms` empty.

```bash
curl 'http://localhost:8000/search?q=employee+shares+vesting'
```
```json
[{"type": "document", "matched_terms": [], "document": {"title": "RSU grant letter"}}]
```

### See clients and documents together

```bash
curl 'http://localhost:8000/search?q=Rossi'
```
```json
[
  {"type": "client", "score": 1.0, "client": {"first_name": "Sofia", "last_name": "Rossi"}},
  {"type": "document", "score": 0.4, "document": {"title": "Certificate of inheritance"}}
]
```

### Filter the same search to documents

```bash
curl 'http://localhost:8000/search?q=Rossi&type=document'
```
```json
[{"type": "document", "score": 0.4, "document": {"title": "Certificate of inheritance"}}]
```

### Search for something unrelated

```bash
curl 'http://localhost:8000/search?q=quantum+chromodynamics'
```
```json
[]
```

### Send a blank query

An empty `q` returns `422` with `Content-Type: application/problem+json`.

```bash
curl -i 'http://localhost:8000/search?q='
```
```json
{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 422,
  "detail": "The request has invalid or missing fields.",
  "errors": [{"field": "q", "message": "Must not be blank"}]
}
```

## Design decisions and trade-offs

Postgres handles text, typo and vector matching in one transactionally consistent
store. Ranking combines keywords and embeddings because the model alone missed
some KYC terms. [A directional concept map](docs/evals/2026-12-12-search-concept-map.md)
raised recall@5 from 0.17 to 0.89 but needs manual upkeep. [Adding embeddings](docs/evals/2026-12-12-search-hybrid.md)
found paraphrases and raised recall@5 to 1.00 on this small English dataset.
The model adds startup time and upload latency. See the [decision log](docs/decision-log.md)
for alternatives and [key design decisions](#key-design-decisions) for a summary.

## Testing

Needs [uv](https://docs.astral.sh/uv/) (Python 3.12 is fetched by uv).

```bash
make setup          # uv sync
make check          # format + lint + typecheck
make test           # hermetic unit tests (no Docker, no network)
make test-db        # repository + SQL tests on a throwaway Postgres (port 55433)
make test-integration  # real embeddings + Postgres, also two fictional Groq uploads if keyed
make eval           # golden metrics without Groq, even if a key is configured
make eval EVAL_WITH_TAGS=1  # opt in to sending all 18 fictional documents to Groq
make eval-holdout   # 96 Groq calls on fictional inputs, consumes quota
make eval-scorers   # check six extractive summaries locally, no judge or database
make eval-judge     # opt in to Opus judging of fictional search and summary cases
make docker-test    # check + unit tests in a clean container
make test-e2e-local # disposable Docker stack including successful creates and pages
make test-e2e       # verified reviewer alias, seeded reads and expected rejections
make test-live      # read-only checks with SEARCH_API_LIVE_URL and SEARCH_API_LIVE_KEY
```

Outside Docker, fastembed downloads its weights on first use. To reuse an existing cache offline,
set `FASTEMBED_CACHE_PATH` to its root and `HF_HUB_OFFLINE=1`. Repeated same-day evals get
numbered filenames under `docs/evals/`. Set `EVAL_OUT_DIR` to direct reports elsewhere.
The optional tag run needs `SEARCH_API_GROQ_API_KEY` and takes about two minutes. It spaces
out uploads to reduce rate limiting, prints coverage and refuses to write a comparison
if any document falls back or lacks tags.

[Deterministic scorers](docs/evals/2026-12-12-scorers.md) check facts, tag rules
and amounts worth reviewing. Run `make eval-scorers EVAL_REPORT=path/to/report.json`
to re-score saved judge inputs locally. Use `make eval-scorers EVAL_GROQ=1` for six
fresh summaries and tag sets. This sends the six fictional documents to Groq with
`SEARCH_API_GROQ_API_KEY` and consumes quota. Both modes print JSON and skip Claude.

The [advisory judge](docs/evals/2026-12-12-judge.md) needs Docker, a signed-in local
`claude` CLI and access to `claude-opus-5-5`. It sends the fixed fictional corpus,
queries and generated examples to Claude in two calls. Search always runs without tags.
`make eval-judge EVAL_GROQ=1 EVAL_LABEL=groq` also sends six fictional document bodies
to Groq for summaries and tags using `SEARCH_API_GROQ_API_KEY`. These calls consume quota.
Compare labelled JSON reports under `build/judge/` or set `EVAL_OUT_DIR`.

For the [live checks](docs/deployment.md#try-the-reviewer-api), use the verified production URL and a private key.

Other targets: `make serve` (local uvicorn with reload; `make db-up && make migrate` first),
`make migrate`, `make db-up`. Seed a locally served API with
`uv run python -m search_api.seed --api-url http://localhost:8000`. `make help` lists everything.

## How work happens here

Agent-first workflow; the rules live in [`AGENTS.md`](AGENTS.md) (`CLAUDE.md` is a symlink to it).

| Step | Command / skill |
|---|---|
| See the next task | `make next-task` |
| Build one slice | `/next-task` (TDD red → green → refactor, verify, PR) |
| Build all slices | `make run-tasks` (fresh CLI context per task; `CLI=claude\|codex`) |
| Open / ship a PR | `/create-draft-pr`, `/local-claude-review`, `/ship-pr` |
| Plan more | `/write-a-prd` → `/prd-to-tasks` |
| Close a PRD | `/archive` (folds knowledge into `docs/`, writes ADRs, archives `.prds/` + `.tasks/`) |

## Progress

| Task | What works | How to try it |
|---|---|---|
| Scaffold | Agentic layer + green skeleton | `make check && make test` |
| Assignment plan | Brief, scope, decision log, spikes, 4 PRDs, 20 tasks, golden dataset | [Requirements review](docs/requirements-review.md) |
| TASK-001 | `POST /clients` → Postgres via compose; migrations; 422/503 problem+json; unit + db test lanes | `make up`, then the curl in Quick start; `make test-db` |
| TASK-002 | Client field validation (`422` with every bad field), case-insensitive unique email (`409`), `GET /clients/{id}` (`404` for unknown/malformed ids), `/health` (`503` when the database is down), problem+json for every error incl. `500` | `make up`; post the same email twice in different case; `curl localhost:8000/clients/abc`; `curl localhost:8000/health`, then `docker compose stop db` and again |
| TASK-003 | `POST /clients/{id}/documents` (`201` + `Location`, `404` unknown client, `422` blank/overlong title or content), `GET /documents/{id}`, `GET /clients/{id}/documents` (newest first); cascading FK to clients | `make up`; create a client, then `curl -i --json '{"title":"Utility bill","content":"Electricity bill for 12 Harbour Road."}' localhost:8000/clients/<id>/documents`; `curl localhost:8000/clients/<id>/documents` |
| TASK-004 | `/docs` + `/openapi.json` (OpenAPI 3.1) with examples and each endpoint's problem+json errors; [`docs/api.md`](docs/api.md) reference; `make seed` loads the golden dataset through the API (idempotent) | Quick start: `make up && make seed`, open `localhost:8000/docs`; run `make seed` again → nothing created |
| TASK-005 | PRD 001 regression gate: every gate + lane green; compose scenarios (201/409/422, documents 201/404/newest first, `/health` 200 → 503 with the db stopped → 200 again, `make seed` twice = 8 clients, 18 documents) re-checked on a fresh stack; `make migrate` failures no longer log row values | `make check && make test && make test-db && make docker-test`; then the TASK-002–004 rows |
| TASK-006 | `GET /search?q=` over clients: typed hits with `score`, `matched_fields`, `matched_terms`; name/email/email-domain words/description substring match, name/email above description; `422` for missing/blank/overlong `q`; odd input (`%`, quotes, SQL-ish, emoji) never fails | `make up && make seed`, then `curl -G --data-urlencode q=NevisWealth localhost:8000/search` → John Doe with `matched_fields: ["email"]` |
| TASK-007 | Client ranking: exact email/name (`1.0`) > every term in name/email, any order (`0.8`) > trigram typo (`Jon Doe`, 0.5–0.7) > description words via English FTS (`0.4`); accents and letter case ignored; folded columns + GIN indexes (migration `0004`) | `make up && make seed`, then `curl -G --data-urlencode "q=Jon Doe" localhost:8000/search` → John Doe first; try `maria garcia`, `Rossi Sofia`, `vineyard` |
| TASK-008 | Documents in `GET /search`: English full-text search on title (weighted) + content, accents ignored, stemming; one list of client and document hits by score (ties → clients first); document hits carry `client_id`, `content_preview` (≤ 300 chars) and a `<mark>`ed `highlight`; `type=client\|document`, `limit` 1–100 (`422` otherwise); new documents searchable at once (migration `0005`) | `make up && make seed`, then `curl -G --data-urlencode "q=cap table" localhost:8000/search` → the cap-table document with `<mark>cap</mark> <mark>table</mark>`; `q=Rossi` → Sofia Rossi, then her certificate; add `&type=document` or `&limit=1` |
| TASK-009 | `make eval`: the 18 golden queries through the real search on a fresh throwaway Postgres → [`docs/evals/2026-12-12-search.md`](docs/evals/2026-12-12-search.md) (+ `.json`): `docs/SCOPE.md` targets, document recall@5, MRR, client top-1, rank of every expected item, failing expectations. Baseline (lexical only): recall@5 0.17, MRR 0.56, client top-1 0.86, 11/18 pass — the concept and paraphrase queries fail, as planned | `make eval` (Docker + uv; `EVAL_LABEL="…"` names the run) |
| TASK-010 | Documents by purpose: a curated wealth/KYC concept map expands `address proof`, `proof of income`, `identity document`, `source of wealth`, `risk appetite`, `estate planning` to the evidence documents (`utility bill`, `payslip`, `passport`, …); directional (`utility bill` is not widened), other query words still required; `matched_terms` shows the expansion that hit (migration `0006`). Eval [`docs/evals/2026-12-12-search-concept-map.md`](docs/evals/2026-12-12-search-concept-map.md): recall@5 0.17 → 0.89, MRR 0.56 → 0.91, 17/18 | `make up && make seed`, then `curl -G --data-urlencode "q=address proof" localhost:8000/search` → the electricity bill first with `matched_terms: ["utility bill", "electricity bill"]`; try `proof of income 2023` |
| TASK-011 | Hybrid document search uses local bge-small embeddings and pgvector (migration `0007`). [Golden evaluation](docs/evals/2026-12-12-search-hybrid.md) reached recall@5 1.00, MRR 0.97 and client top-1 1.00. | After `make seed`, try `curl -G --data-urlencode "q=employee shares vesting" localhost:8000/search`. Run `make reindex` to rebuild stored vectors. |
| TASK-012 | [PRD 002 regression](docs/evals/2026-12-12-search-prd-002.md) passed 18/18. Both assignment examples rank first. | Run `make seed`, then replay the [nine examples](#examples). Use `make eval` to check ranking. |
| TASK-013 | Documents include `summary`, `summary_source` and `tags`. Search hits include the stored summary. | Run `make seed` and [find proof of address](#find-proof-of-address). Use the hit's id in `GET /documents/{id}` to see the extractive source and empty tags. |
| TASK-014 | [Optional Groq summaries](#optional-groq-summaries) fall back to local extraction. | Set `SEARCH_API_GROQ_API_KEY` and run `make test-integration` to check facts from a utility bill and an RSU grant. |
| TASK-015 | [Groq tags in keyword search](docs/evals/2026-12-12-search-tags.md) carry more weight than content and less than the title. | Compare `make eval` with `make eval EVAL_WITH_TAGS=1` using a Groq key. |
| TASK-016 | Uploads returned 201 with or without a key and when Groq was unreachable. | Upload the same fictional bill using [these settings](#optional-groq-summaries) in each mode and compare `GET /documents/{id}` with the [regression results](docs/development-history.md#2026-12-12--task-016-summary-regression). |
| TASK-017 | A protected Vercel preview embedded `address proof` in 17 ms warm (median). | [Repeat the bundled and download trials](docs/deployment.md#repeat-the-comparison). |
| TASK-018 | [Optional API keys](#optional-api-keys) protect reads, writes and searches. | Set `SEARCH_API_API_KEYS`, run `make seed` and use **Authorize** at `/docs`. |
| TASK-019 | Vercel serves the seeded Neon workspace. | Follow the [deployment guide](docs/deployment.md) and run `make test-live` to verify access and rankings. |
| TASK-020 | [All 13 requirements](docs/SCOPE.md) verified. Local access logs omit search queries. | Run [Quick start](#quick-start) and replay the [nine examples](#examples) or run [the checks](#testing). |
| TASK-021 | Eight read-only checks cover reviewer access, the original examples, semantic search, summary consistency and empty results. | [Run `make test-live`](docs/deployment.md#try-the-reviewer-api) to see first and repeat search times. |
| TASK-022 | Both [seed paths](docs/development-history.md#task-022) restore missing demo documents and stop on ambiguous records. | Run `make seed` twice on a fresh stack. The second run reports 8 clients and 18 documents already present. |
| TASK-023 | Rehearsed a seed conflict and a failed smoke check after promotion. | Run [the local recovery drill](docs/deployment.md#rehearse-locally) with `bash scripts/rehearse.sh`. |
| TASK-024 | [Regression results](docs/development-history.md#task-024) confirm both seed retries, both recovery scenarios, eight hosted checks and all search targets. | Run [the checks](#testing) and [the recovery drill](docs/deployment.md#rehearse-locally). |
| TASK-025 | [Opus review](docs/evals/2026-12-12-judge.md) of 18 rankings and six summary cases, with separate tag scores when available. | Run `make eval-judge` or opt in to Groq as well with `EVAL_GROQ=1`. |
| TASK-026 | [Audited search and generation scores](docs/evals/2026-12-12-scorers.md) with real rankings and corrupted controls. | Run `make eval` and `make eval-scorers`. |
| TASK-027 | [Held-out summary benchmark](docs/evals/2026-12-12-holdout.md) with repeated trials and fixed scorers. | Run `make eval-holdout > report.json` with a Groq key. |
| TASK-028 | [Pagination and load test](docs/evals/2026-12-12-search-pages.md#scale-check). | Follow the [cursor example](docs/api.md#pagination). |
| TASK-029 | [Hosted walkthrough](docs/demo.md), input limits and error recovery. | Run `make test-e2e` and `make test-e2e-local`. |
| TASK-030 | [Delete one document or a client and every owned document](docs/api.md#permanent-deletion-in-api-03). | Run `make test-e2e-local` on disposable data. |

| TASK-031 | Interactive browser playground and sample generator. | Run `make test-playground`. |

## Key design decisions

Full reasoning and revisit triggers in [`docs/decision-log.md`](docs/decision-log.md).

| Decision | Why (one line) |
|---|---|
| [One Postgres store](docs/adr/0007-postgres-storage.md) with pgvector and pg_trgm (D-002, D-024) | One light service covers every search primitive; ES would add dual-write, a JVM in compose and a paid deploy |
| Hybrid lexical + semantic search fused with RRF (D-003) | Spike: small embedding models alone miss `address proof → utility bill`; keyword search alone misses paraphrases |
| Curated wealth/KYC concept map for query expansion (D-005) | That link is compliance domain knowledge; deterministic and explainable |
| Local fastembed bge-small embeddings (D-004) | Offline for reviewers, no keys; best of 8 small models in the spike |
| [Index document type and purpose](docs/adr/0004-search-tags.md) (D-039) | The same summary call can supply new search terms. Keeping the original vectors for empty tags preserves offline search. |
| [One bounded Groq call with local fallback](docs/adr/0003-groq-summaries.md) (D-007, D-038) | A slow or malformed response from the open model still leaves the advisor with a stored summary. |
| `/search` returns a typed array with `matched_fields`/`matched_terms` (D-010) | Keeps the brief's array contract and explains each hit |
| problem+json errors, 404/409/422/401/503 (D-012) | "Proper HTTP codes" is an explicit requirement |
| Document content stored verbatim; FK to clients backs the service check (D-028) | The advisor's text is not rewritten; orphan documents are impossible |
| [Check the key generation and schema before restoring a build](docs/deployment.md#recover-a-release) (D-046) | A previous deployment can accept retired keys while the database retains newer migrations. |
| Time the same hosted search twice (D-044) | The first and repeat requests show reviewer experience. Worker idle time is unknown. |
| Disable local Uvicorn access logs (D-043) | Search URLs can contain full names and email addresses. Startup and error logs remain available. |
| Production credentials required (D-042) | A missing key blocks Vercel startup. In-process seeding uses the direct Neon connection and the same model as the deployed API. |
| Vercel + Neon with [bundled bge-small](docs/deployment.md#vercel-embedding-measurements) (D-016, D-041) | The probe fit at 265.62 MB before optimization and loaded the model without a runtime download. |
| Optional `X-API-Key` (D-017, D-040) | Reviewers can use curl or Swagger without accounts. Every key grants access to the same workspace. |
| Same `make test-db` (compose throwaway Postgres) locally and in CI (D-025) | One code path for the SQL lane; never touches dev data |
| Strict JSON content type kept (D-026) | Don't guess body formats; FastAPI's CSRF-safe default |
| Email checked by `email-validator`, stored as submitted, unique on `lower(email)` (D-027) | Contract returns the email as typed; well-tested rules instead of a regex |
| Verify fixtures through the public API on retry (D-045) | Checking the full client and owned documents allows safe recovery after a partial import. |
| OpenAPI shows the real problem+json errors, examples from the golden data (D-030) | `/docs` is a deliverable; FastAPI's default 422 shape is never sent |
| Client tiers: exact > every term > trigram typo > description FTS, accent-folded, non-overlapping score bands (D-032) | The obvious answer comes first; typos and accents still find the client; all four checks are GIN-indexed |
| Documents by English FTS (title weighted over content, accents folded), scores normalised to the best document, merged with clients by score, ties → clients (D-033) | Stemmed, indexed keyword search that is searchable on insert; a name still lists the client before her documents |
| `make eval` scores the golden queries on the mixed result list, through the in-process API over a fresh throwaway Postgres (D-034) | Measures what the advisor sees, including cross-type burial; every run starts from the same rows and never touches dev data |
| Concept map: purpose → evidence phrases, directional, other query words kept, evidence at half weight and reported in `matched_terms` (D-035) | `address proof` finds the utility bill (#1); `utility bill` stays precise; recall@5 0.17 → 0.89 |
| [Reciprocal rank fusion](docs/adr/0001-hybrid-document-search.md) with k=60 and a cosine floor of 0.67 (D-036) | The RSU grant matches a paraphrase. Weak similarities drop out. When no document matches both channels, the best document ties a description hit, keeping the client first. |
| [Summarize once during upload](docs/adr/0002-summaries-at-ingest.md) and backfill on upgrade (D-008, D-037) | Document reads and search hits share the same summary immediately, even offline. |
| [Advisory quality checks](docs/adr/0008-advisory-judge.md) stay outside CI (D-047) | A judge can flag omitted corrections and noisy hits. Its grades vary between runs. |
| Separate no-match, fact and tag checks from model grades (D-048) | A high average can hide false positives, omitted amounts and incorrect tags. |
| Freeze expectations before comparing variants (D-049) | Keeps the test separate from the examples that prompted the revision. |
| Keyset pagination and fixed ranking windows (D-050) | Bound responses while keeping page boundaries stable. |
| Separate hosted rejections from disposable writes (D-051) | Keep the shared demo stable while testing successful creates and deletes locally. |
| Delete by primary key and cascade in Postgres (D-052) | One transaction removes the record and its search entries without loading the inventory. |
