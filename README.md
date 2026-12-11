# search-api

Search API across **clients** and **clients' documents** for wealth advisors (Nevis home
assignment). Find a client by a fragment of name, email or company (`NevisWealth` →
`john.doe@neviswealth.com`) and documents by what they are for (`address proof` → a utility bill).

**Status: planned, implementation starting.** The brief, scope, decisions, PRDs and tasks are in
place; progress is tracked below.

| Read this | For |
|---|---|
| [`docs/assignment/README.md`](docs/assignment/README.md) | The brief (paraphrased) and its API sketch |
| [`docs/SCOPE.md`](docs/SCOPE.md) | Requirement checklist R1–R13, quality targets, assumptions, cut order |
| [`docs/decision-log.md`](docs/decision-log.md) | **Every decision with its why, alternatives and revisit trigger** |
| [`docs/architecture.md`](docs/architecture.md) | Components, data model, search pipeline |
| [`docs/spikes/`](docs/spikes/) | Evidence: embedding-model test, Postgres vs Elasticsearch/OpenSearch |
| `.prds/`, `.tasks/` | Plans (4 PRDs) and 20 task slices |

## Planned stack

FastAPI (Python 3.12) · Postgres 17 with `pg_trgm`, full-text search and `pgvector` · local
embeddings (fastembed `BAAI/bge-small-en-v1.5`) · hybrid ranking (lexical + wealth/KYC concept map +
semantic, fused with RRF) · optional summaries via an open model on Groq (`openai/gpt-oss-20b`) with
an offline fallback · docker-compose · deploy on Vercel + Neon with an API key.

## Quick start (development)

```bash
make setup          # uv sync
make check          # format + lint + typecheck
make test           # hermetic unit tests
make db-up          # local Postgres with pgvector/pg_trgm on localhost:55432
make docker-test    # same gate in a clean container
```

Run the API (no `.env` or keys needed):

```bash
make up             # docker compose: db + api on localhost:8000 (api migrates on start)
curl -i --json '{"first_name":"John","last_name":"Doe","email":"john.doe@neviswealth.com"}' \
  localhost:8000/clients            # → 201, Location: /clients/{id}
curl -i localhost:8000/clients/<id> # → 200 (404 problem+json for an unknown or malformed id)
curl -i --json '{"title":"Utility bill","content":"Electricity bill for 12 Harbour Road."}' \
  localhost:8000/clients/<id>/documents  # → 201, Location: /documents/{id}
curl localhost:8000/clients/<id>/documents  # → that client's documents, newest first
curl localhost:8000/health          # → {"status":"ok","database":"ok"} (503 when the db is down)
make db-psql        # select * from clients; select * from documents;
make down
```

Bodies must be JSON with `Content-Type: application/json` (`curl --json`, or `-H` with `-d`; D-026).
Other targets: `make serve` (local uvicorn with reload; `make db-up && make migrate` first),
`make migrate`, `make test-db` (repository + SQL tests on a throwaway Postgres, port 55433).
`make seed` arrives with TASK-004.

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
| Plan | Brief, scope, decision log, spikes, 4 PRDs, 20 tasks, golden dataset | `make next-task` |
| TASK-001 | `POST /clients` → Postgres via compose; migrations; 422/503 problem+json; unit + db test lanes | `make up`, then the curl in Quick start; `make test-db` |
| TASK-002 | Client field validation (`422` with every bad field), case-insensitive unique email (`409`), `GET /clients/{id}` (`404` for unknown/malformed ids), `/health` (`503` when the database is down), problem+json for every error incl. `500` | `make up`; post the same email twice in different case; `curl localhost:8000/clients/abc`; `curl localhost:8000/health`, then `docker compose stop db` and again |
| TASK-003 | `POST /clients/{id}/documents` (`201` + `Location`, `404` unknown client, `422` blank/overlong title or content), `GET /documents/{id}`, `GET /clients/{id}/documents` (newest first); cascading FK to clients | `make up`; create a client, then `curl -i --json '{"title":"Utility bill","content":"Electricity bill for 12 Harbour Road."}' localhost:8000/clients/<id>/documents`; `curl localhost:8000/clients/<id>/documents` |
| TASK-004 | _API docs + seed_ | |
| TASK-006–011 | _Search: clients, documents, eval, concept map, semantic_ | |
| TASK-013–015 | _Summaries (extractive, Groq), enrichment tags_ | |
| TASK-017–020 | _Vercel spike, API key, deploy, submission_ | |

## Key design decisions

Full reasoning and revisit triggers in [`docs/decision-log.md`](docs/decision-log.md).

| Decision | Why (one line) |
|---|---|
| Postgres + pgvector + pg_trgm, not Elasticsearch/OpenSearch (D-002, D-024) | One light service covers every search primitive; ES would add dual-write, a JVM in compose and a paid deploy |
| Hybrid lexical + semantic search fused with RRF (D-003) | Spike: small embedding models alone miss `address proof → utility bill`; keyword search alone misses paraphrases |
| Curated wealth/KYC concept map for query expansion (D-005) | That link is compliance domain knowledge; deterministic and explainable |
| Local fastembed bge-small embeddings (D-004) | Offline for reviewers, no keys; best of 8 small models in the spike |
| Groq open model for summaries + extractive fallback (D-007) | Owner wants open models; the API keeps working without a key |
| `/search` returns a typed array with `matched_fields`/`matched_terms` (D-010) | Keeps the brief's array contract and explains each hit |
| problem+json errors, 404/409/422/401/503 (D-012) | "Proper HTTP codes" is an explicit requirement |
| Document content stored verbatim; FK to clients backs the service check (D-028) | The advisor's text is not rewritten; orphan documents are impossible |
| Vercel + Neon, `X-API-Key` (D-016, D-017) | Owner's choice; free tiers; simplest credential for reviewers |
| Same `make test-db` (compose throwaway Postgres) locally and in CI (D-025) | One code path for the SQL lane; never touches dev data |
| Strict JSON content type kept (D-026) | Don't guess body formats; FastAPI's CSRF-safe default |
| Email checked by `email-validator`, stored as submitted, unique on `lower(email)` (D-027) | Contract returns the email as typed; well-tested rules instead of a regex |
