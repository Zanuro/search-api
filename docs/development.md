# Local development and checks

## Quick start

Needs Docker with Compose and `make`. No `.env`, keys or local Python required.

```bash
# Run from the repository root.
make seed    # build, start, migrate and load 8 clients and 18 documents
```

The runtime image downloads bge-small once at build time. After the build the model works
offline. **Upgrading an existing database?** Run `make reindex` after `make up` to embed
previously stored documents. Repeat after changing models or chunking. New documents are
indexed on creation. Migration `0008` fills in summaries automatically on `make up`.
The default setup selects up to three sentences from each new upload. See the [summary checks](evals/058-summaries.md).

```bash
curl -G --data-urlencode "q=employee shares vesting" localhost:8000/search  # RSU grant letter
```

Then open **http://localhost:8000/docs** (Swagger UI: every endpoint, example and error) or read
[`docs/api.md`](api.md) (Markdown reference with curl examples). `make down` stops
the stack and keeps the data.

If a seed is interrupted, rerun `make seed` with one importer at a time. It checks each
owner and document, adds missing fixtures and reports created and existing counts.
A complete retry creates zero rows. On a conflict, [inspect the named fixture](deployment.md#release-and-rotate)
before retrying.

Run the [search examples](examples.md) before adding your own data. These optional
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

Use `Content-Type: application/json` for these examples. [File uploads](api.md#file-imports) use multipart forms.

## Local troubleshooting

- **You already have local records.** To try the examples on a separate volume,
  stop the old stack with `make down`, then run `COMPOSE_PROJECT_NAME=search-review make seed`.
  Use `COMPOSE_PROJECT_NAME=search-review make down` to stop that copy.
  Keep the same project name for subsequent commands against the copy.
- **A port is busy.** The API uses port 8000 and PostgreSQL uses 55432.
  Run `SEARCH_API_PORT=8100 SEARCH_API_DB_PORT=55435 make seed` and open
  [the alternate playground](http://localhost:8100/). Use the same variables when restarting.
- **The first build fails.** Check `docker info` and `docker compose version`.
  The build needs network access for the base images, locked dependencies and embedding
  model. Retry `make seed` once connectivity is restored.
- **The playground is empty.** Check `docker compose ps`, then `docker compose logs --tail=50 api`.
  Confirm [health](http://localhost:8000/health) reports the database as `ok` and
  rerun `make seed`. Plain `make up` starts the services without adding examples.
- **Compose rejects `!override`.** Update the Compose plugin before running the
  disposable browser and HTTP tests. They use random local ports.
- **Chromium reports missing Linux libraries.** Install the dependencies with the
  [same command used in CI](../.github/workflows/ci.yml), then retry `make test-playground`.

## API

| Request | Result |
|---|---|
| `POST /clients` | `201` with the client and a `Location` header. Duplicate email returns `409`. |
| `POST /clients/{client_id}/documents` | `201` with the indexed document and its summary. Unknown client returns `404`. |
| `POST /clients/{client_id}/documents/upload` | [File imports](api.md#file-imports) return `201` when ready or `202` for a partial transfer or queued job. |
| `GET /documents/{document_id}/status` | Check indexing progress after a file enters the queue. |
| `DELETE /documents/{document_id}` | `204` removes one document and its search entries. |
| `DELETE /clients/{client_id}` | `204` removes the client **and all their documents**. |
| `GET /search?q=…` | `200` with ranked clients and documents. Filter by `type` or cap results with `limit`. Blank queries return `422`. |

Every configured key can [permanently delete records](api.md#permanent-deletion-in-api-03) in this shared workspace. Unknown and previously deleted IDs return `404`. Test with `make test-e2e-local`.

See [all operations and error bodies](api.md) or the [live schema](https://nevis-search-api.vercel.app/openapi.json).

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

## Local Qwen summaries

Start Ollama on the host (`ollama serve` in a separate terminal if needed).
Run `make qwen` once. It uses curl and shasum to verify the pinned Q4_K_M weights
from the [financial document benchmark](evals/069-local-summaries.md) and installs
them as `nevis-qwen`. Allow about 5 GB of free disk during installation.

1. Set `SEARCH_API_LOCAL_QWEN=true` in your ignored `.env`.
2. Run `make seed` for a fresh workspace or `make up` for existing data.
3. [Upload a new document](api.md#post-clientsclient_iddocuments--add-a-document).
   Check for `"summary_source": "llm"` and tags. Existing rows keep their summaries.
   Use `ollama ps` to see the loaded model.

Qwen takes precedence over a Groq key. Only the local model receives the body.
If it fails, exceeds 30 seconds or returns invalid data, the API selects sentences
locally and returns `"summary_source": "extractive"` with no tags. Check
`docker compose logs api` and `ollama show nevis-qwen`. The first request loads
the model into memory. Override the deadline with `SEARCH_API_SUMMARY_TIMEOUT_S`.

Docker Desktop connects to the host via `host.docker.internal:11434`. If your
Docker engine cannot reach the host loopback interface, keep Ollama private
and run the API on the host with `make db-up && make migrate && make serve`
after stopping the Compose API. Host mode uses `127.0.0.1:11434`.
Set `SEARCH_API_LOCAL_QWEN=false` and run `make up` to switch back.

## Query embedding cache

The [cache](architecture.md#what-runs-on-each-search) holds 128 vectors per API
process. Set `SEARCH_API_QUERY_CACHE_SIZE` to 0 to disable it or 1–1024 to tune it.
Restart with `make up` after changing the value. No extra service is required.

## Optional Groq summaries

With local Qwen disabled, the API uses GPT-OSS 20B when keyed. To try it,
set `SEARCH_API_GROQ_API_KEY` in your local `.env`, run `make up` and upload a new document
using the [document example](api.md#post-clientsclient_iddocuments--add-a-document).
A successful completion returns `"summary_source": "llm"` and short type and purpose tags.
For example, a utility bill can carry `["utility bill", "proof of address"]`. Search includes
`tags` in `matched_fields` when they match. Without a key, on timeout, or on an HTTP error or
invalid response, uploads return 201 with an extractive summary and empty tags. Existing
documents keep their stored summaries and tags.

**When Groq is selected, uploads including new fixtures from `make seed` send document text to Groq.** This includes any
personal data in that text. The API omits the title and client record. Default settings
in [`.env.example`](../.env.example) use `SEARCH_API_SUMMARY_MODEL=openai/gpt-oss-20b`, a
`SEARCH_API_SUMMARY_TIMEOUT_S` of 5 seconds and the first `SEARCH_API_SUMMARY_MAX_INPUT_CHARS`
(12,000 characters). For [long queued imports](architecture.md#file-imports), the worker
selects sentences across sections before sending the bounded text. Check important
facts against the original.

## Testing

Needs [uv](https://docs.astral.sh/uv/) (Python 3.12 is fetched by uv).

```bash
make setup          # uv sync
make check          # format + lint + typecheck
make test           # hermetic unit tests (no Docker, no network)
make test-db        # repository + SQL tests on a throwaway Postgres (port 55433)
make test-integration  # real embeddings + Postgres, also two fictional Groq uploads if keyed
make benchmark-imports # compare immediate and queued file imports
make benchmark      # isolated, warm search through 20,018 documents (several minutes)
make eval EVAL_DATASET=evals/datasets/search_followup.json EVAL_OUT_DIR=build/followup
make eval EVAL_DATASET=evals/datasets/search_independent.json EVAL_OUT_DIR=build/independent
make eval           # golden metrics without Groq, even if a key is configured
make eval EVAL_DATASET=evals/datasets/search_extended.json  # or search_heldout.json
make eval EVAL_WITH_TAGS=1  # opt in to sending all 18 fictional documents to Groq
make eval-holdout   # 96 Groq calls on fictional inputs, consumes quota
make eval EVAL_KEYWORD_ONLY=1 EVAL_OUT_DIR=build/keywords  # compare without semantic retrieval
make eval-scorers   # check six extractive summaries locally, no judge or database
make eval-embeddings # opt-in embedding model comparison (downloads models, see below)
make eval-judge     # opt in to Opus judging of fictional search and summary cases
make docker-test    # check + unit tests in a clean container
make test-playground # Playwright desktop and mobile checks on disposable data
make test-readme     # check diagrams, links and the offline playlist (npm and Chromium)
make record-demos    # record thirteen browser journeys with Playwright and FFmpeg
make test-e2e-local # disposable Docker stack including successful creates and pages
make test-e2e       # verified reviewer alias, seeded reads and expected rejections
make test-live      # read-only checks with SEARCH_API_LIVE_URL and SEARCH_API_LIVE_KEY
```

On pull requests and pushes to main, the Playwright job installs Chromium's
system dependencies and runs `make test-playground` against isolated Docker
services with a temporary key. It checks Swagger, owner searches, the sample
generator, manual writes, errors and mobile layouts, including 320 px. Run the same target
locally to reproduce a failure. No hosted credentials are needed.

Outside Docker, fastembed downloads its weights on first use. To reuse an existing cache offline,
set `FASTEMBED_CACHE_PATH` to its root and `HF_HUB_OFFLINE=1`. Repeated same-day evals get
numbered filenames under `docs/evals/`. Set `EVAL_OUT_DIR` to direct reports elsewhere.
The optional tag run needs `SEARCH_API_GROQ_API_KEY` and takes about two minutes. It spaces
out uploads to reduce rate limiting, prints coverage and refuses to write a comparison
if any document falls back or lacks tags.

[Deterministic scorers](evals/2026-12-12-scorers.md) check facts, tag rules
and amounts worth reviewing. Run `make eval-scorers EVAL_REPORT=path/to/report.json`
to re-score saved judge inputs locally. Use `make eval-scorers EVAL_GROQ=1` for six
fresh summaries and tag sets. This sends the six fictional documents to Groq with
`SEARCH_API_GROQ_API_KEY` and consumes quota. Both modes print JSON and skip Claude.

The [advisory judge](evals/2026-12-12-judge.md) needs Docker, a signed-in local
`claude` CLI and access to `claude-opus-5-5`. It sends the fixed fictional corpus,
queries and generated examples to Claude in two calls. Search always runs without tags.
`make eval-judge EVAL_GROQ=1 EVAL_LABEL=groq` also sends six fictional document bodies
to Groq for summaries and tags using `SEARCH_API_GROQ_API_KEY`. These calls consume quota.
Compare labelled JSON reports under `build/judge/` or set `EVAL_OUT_DIR`.
`make eval-judge EVAL_DATASET=evals/datasets/search_heldout.json` (or `search_extended.json`)
judges another query set; only files whose SHA-256 is listed in `evals/judge/cases.py` are sent
(D-080). After editing a dataset, review it and update its digest, or the judge refuses it.

The judge accepts the golden, previously held-out and extended sets. All three
now serve as regression tests. [Replay the eight search suites](evals/075-results.md#reproduce)
to include strict relevance, separate portfolios, paraphrases and competing evidence.
Use fresh examples to measure performance on unfamiliar data. See [models and metrics](models.md).

### Embedding model benchmark (opt-in)

`make eval-embeddings` answers "is `BAAI/bge-small-en-v1.5` still the right model?" (TASK-049,
D-073). It is not part of CI and downloads several gigabytes of model weights on the first run.

```bash
make eval-embeddings                                 # every planned candidate
make eval-embeddings EMBED_MODELS="BAAI/bge-small-en-v1.5 (production),thenlper/gte-base"
make eval-embeddings EVAL_OUT_DIR=/tmp/emb           # keep the report out of docs/evals
```

The target starts the throwaway `evaldb` (port `EVAL_DB_PORT`, default 55434) and removes it
afterwards. For each candidate it downloads the weights into `FASTEMBED_CACHE_PATH`, default
`~/.cache/fastembed`, outside the repository. Model files are never committed. Each model then
runs in its own worker process, so peak RSS and cold load belong to that model alone. The worker
loads offline (`local_files_only`), creates one database per dataset, applies the migrations in
memory with the model's own `vector(N)` column, ingests the seed through the API and sends every
query through `GET /search`. Production migrations and settings are not changed. It sweeps the
semantic floor from 0.30 to 0.90 and picks each model's floor on the golden set only. The
held-out (`search_heldout.json`) and multilingual (`search_multilingual.json`: Spanish,
French, German and Romanian queries plus six non-English documents) sets are reported at that
floor and at the production 0.67. The report goes to `docs/evals/<date>-embeddings.md` and
`.json`.

Candidates come from fastembed's `TextEmbedding.list_supported_models()` for the pinned version
(`evals/embeddings/candidates.py`). Each one runs with the query and passage prefixes from its
model card. Every other model in that list appears under "Skipped" with a reason.
`test_embedding_candidates.py` fails when a fastembed upgrade lists a model that has not been
classified. `multilingual-e5-small` is missing from fastembed 0.9.1's list, so the benchmark
registers it with `add_custom_model`. A switch to it in production would need the same
registration. With the weights cached, the 21-model run took under 3 minutes on a 12-core Mac; the first run downloads about 7 GB. The unit tests
cover planning, the schema override, the adapters, scoring, the floor sweep and report
rendering with fake models and never download anything.

The eval tooling is the top-level [`evals`](../evals/) package, beside `evals/datasets/`:
`__main__.py` (`make eval`), `benchmark.py` (`make eval-scorers`), `holdout.py`
(`make eval-holdout`) and `judge/` (`make eval-judge`). Run it from the repository root, e.g.
`uv run python -m evals --help`. It is not installed with `search_api`, so the runtime image and
the Vercel bundle do not contain it (D-059). `make check` and `make test` cover it.

For the [live checks](deployment.md#try-the-reviewer-api), use the verified production URL and a private key.

Other targets: `make serve` (local uvicorn with reload; `make db-up && make migrate` first),
`make migrate`, `make db-up`. Seed a locally served API with
`uv run python -m search_api.seed --api-url http://localhost:8000`. `make help` lists everything.
