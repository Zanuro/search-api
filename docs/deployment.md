# Deployment

## Try the reviewer API

See [demo paths](demo.md) for the full assignment walkthrough. The optional
`make test-e2e` command sends rejected POST requests as well as GETs. The
release smoke command remains read-only.

Open [Swagger UI](https://nevis-search-api.vercel.app/docs), click **Authorize**
and paste the key supplied privately. Open **GET /search**, choose **Try it out**,
set `q` to `NevisWealth` or `address proof` and click **Execute**. For the latter,
set `limit=3` and look for **Electricity bill March 2024**. Other bills may rank
ahead of it. The live smoke test uses the same three-result request. Each key allows
reads and writes across this shared workspace. Starting in 0.3 every key can
permanently delete clients and documents. Use fictional data only. Each key may
send 60 reads and 30 writes per minute. The next request in either category gets `429` with
`Retry-After` ([limits](api.md#rate-limits-and-the-document-cap)).

For read-only checks, set `SEARCH_API_LIVE_URL=https://nevis-search-api.vercel.app`
and `SEARCH_API_LIVE_KEY` in your environment or ignored local `.env`. Run
`make test-live` after `make setup`. Use only the verified project alias with
no trailing slash. The tests reject non-HTTPS and non-Vercel origins and do
not follow redirects. Each GET has a 60-second timeout. The default test lane
excludes the `live` marker.

The first eight checks cover public database readiness, Swagger with the header scheme,
separate 401 challenges for missing and invalid keys, both assignment examples,
semantic search and an unrelated query. A clean demo returns no results for
`quantum chromodynamics`. Check for added data before assuming a ranking failure.

Each key's [request budget](api.md#rate-limits-and-the-document-cap) applies to
these runs; requests answered `401` and public paths are not counted. Measured on a
local stack, `make test-live` spends 6 reads. A hosted `make test-e2e` spends 42
reads and 7 writes (its rejected POSTs). Both commands fit in one minute's read
budget. Together they spend 7 of the 30 writes. A reviewer clicking through
Swagger with the same key in that minute shares the budget. The disposable stacks
raise both budgets.

The ninth check fetches the [public playlist](https://nevis-search-api.vercel.app/walkthroughs/index.html)
without a key, compares the player with this checkout and requests the opening
bytes of every video. A `206` response allows a browser to seek within a clip.
These static requests spend no API budget. Use the same revision as the release
when comparing the playlist.

The suite starts with two searches for `employee shares vesting`. Both must find
the seeded RSU grant in the first three results with no keyword match. The
nonblank summaries must match the document fetched by ID. The reported first and
repeat times include network latency. Worker idle time is unknown. The local p95
target is unchanged.

### Repeat the checks on a disposable stack

Run this in Bash with ports 58121 and 58122 free. It generates a temporary key,
uses loopback for the eight API checks and removes only its own Compose project
and volume. It does not read the live settings. The hosted playlist check runs
on Vercel. Locally, open [the player](demos/index.html) directly.

```bash
(
set -euo pipefail
export COMPOSE_FILE=compose.yaml COMPOSE_PROJECT_NAME="task021-$RANDOM-$$"
export SEARCH_API_PORT=58121 SEARCH_API_DB_PORT=58122 SEARCH_API_GROQ_API_KEY=''
SEARCH_API_API_KEYS="$(openssl rand -hex 24)"
export SEARCH_API_API_KEYS
trap 'docker compose --profile seed down -v' EXIT
docker compose up -d --build --wait db api
docker compose --profile seed run --rm seed | tail -1
uv run --locked python - <<'PY'
import os
import httpx
import pytest
from pydantic import SecretStr
from tests.live import checks

key = SecretStr(os.environ["SEARCH_API_API_KEYS"])
with httpx.Client(base_url="http://127.0.0.1:58121", trust_env=False) as api:
    try:
        first, repeat = checks.semantic(api, key)
        print(f"Semantic search first={first:.3f}s repeat={repeat:.3f}s")
        checks.health(api)
        checks.swagger(api)
        checks.challenge(api, invalid=False)
        checks.challenge(api, invalid=True)
        checks.client(api, key)
        checks.address(api, key)
        checks.unrelated(api, key)
    except pytest.fail.Exception as exc:
        raise SystemExit(str(exc)) from None
print("All eight checks passed")
PY
)
```

## Set up a deployment

1. Create a dedicated **Free** Neon database. This instance runs Postgres 18 in
   Frankfurt. The migration role needs permission to install `vector`, `pg_trgm`
   and `unaccent`. Retain the TLS parameters in both Neon connection strings.
2. Create an empty Vercel project in the intended team with Python functions and
   a production alias accessible to API clients. Keep preview protection enabled.
   The function runs in `fra1` near Neon. Releases use the CLI from a staging
   directory. A Git build of the repository root would omit the staged model.
3. Set sensitive **Production** variables in the Vercel project. Use the pooled
   Neon URL for `SEARCH_API_DATABASE_URL` and a randomly generated secret from
   a password manager for `SEARCH_API_API_KEYS`. The Vercel entry point refuses
   startup without both. Local and Compose auth remains optional. To use GPT-OSS 20B,
   set `SEARCH_API_GROQ_API_KEY` as a sensitive production variable and redeploy.
   New uploads send up to 12,000 characters of body text to Groq by default.
   Leave the key unset for extractive summaries. Keep `SEARCH_API_LOCAL_QWEN` unset
   on Vercel. Release seeding uses extraction and preserves existing summaries.
   Generate a separate high-entropy `CRON_SECRET` as a sensitive Production
   variable before deploying. Vercel [Cron](https://vercel.com/docs/cron-jobs/manage-cron-jobs)
   sends it as a bearer token to `/internal/imports` daily at the scheduled UTC hour.
   This performs cleanup and resumes one abandoned job. A reviewer key cannot invoke it.
   The playground sends 4 MiB parts to stay under the
   [function payload limit](https://vercel.com/docs/functions/limitations).
   The abuse limits below have safe defaults in code, so they need no variable unless
   the owner wants other values. Each is a positive integer.

| Production variable | Default | Effect |
|---|---|---|
| `SEARCH_API_READS_PER_MINUTE` | `60` | `GET` requests per key per clock minute, counted in Neon (D-069) |
| `SEARCH_API_WRITES_PER_MINUTE` | `30` | `POST`/`DELETE` requests per key per clock minute, counted in Neon (D-099) |
| `SEARCH_API_MAX_DOCUMENTS` | `500` | Stored documents before uploads get `409` (D-070) |
| `SEARCH_API_EMBEDDING_THREADS` | `2` on Vercel | ONNX threads per embedding call, 1–64 (D-071) |

   Leave `SEARCH_API_EMBEDDING_THREADS` unset. A Vercel function gets 2 GB with 1 vCPU
   (Standard, the only size on Hobby) or 4 GB with 2 vCPUs (Performance), and the size is not
   set in `vercel.json`. The entry point therefore uses 2 threads, whatever CPU count the function
   reports. Elsewhere the default is the CPU count capped at 8. In a Linux container limited to one
   CPU, 8 threads made a 5k-word upload four times slower than 2. Peak memory for that upload was
   about 605 MB at any thread count.

   The counts live in the `rate_limit_windows` table (migration `0010`), keyed by the
   SHA-256 fingerprint of each key, never the key. A key over its budget gets `429`
   and `Retry-After`; nothing reaches the route. If Neon is unreachable during the
   check the request gets `503`, never a free pass. A key removed from
   `SEARCH_API_API_KEYS` leaves at most two small rows behind.
4. Install Git, Bash, Make, uv, Python 3.12, `jq`, `shasum` and the Vercel CLI
   (tested with 50.17.1). Authenticate using `vercel login` and run `make setup`.
   Export the following variables from a secure shell or secret manager.
   The release script requires exported values. It does not source `.env`.

| Local release variable | Value |
|---|---|
| `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | Team and existing project IDs from Vercel settings |
| `SEARCH_API_DATABASE_URL` | **Direct** Neon URL for the same database and branch as production |
| `SEARCH_API_LIVE_URL` | Production origin, e.g. `https://nevis-search-api.vercel.app` |
| `SEARCH_API_LIVE_KEY` | One accepted key for that deployment |

Keep secrets out of shell arguments, git, logs and screenshots. Use a dedicated release
shell. Never point a disposable test or evaluation database at Neon.

If you overrode the earlier `SEARCH_API_WRITES_PER_HOUR` setting, remove it
and set `SEARCH_API_WRITES_PER_MINUTE` to the desired minute allowance.
The old variable no longer controls the limit. The database schema is unchanged.

## Deploying this version

The [live schema](https://nevis-search-api.vercel.app/openapi.json) reported **0.5.0**
on 15 December 2026. This version adds [file uploads and status checks](api.md#file-imports).
Migration [0012_imports](../migrations/0012_imports.sql) stores temporary file parts,
jobs and passage checkpoints. The API runs the worker. Poll the status URL for
prompt recovery, since the [daily maintenance request](architecture.md#file-imports)
can resume only one job per invocation.

Apply [0013_pdf_pages](../migrations/0013_pdf_pages.sql) before running the build
with PDF citations. Both tables default to empty page offsets so older workers
can keep writing. Existing documents and jobs lack page information. Reindexing
embeddings cannot reconstruct it. Upload the original PDF again for citations.

Check the production target’s `commit` metadata in Vercel to identify the deployed
revision. Several revisions can share one OpenAPI version.

### Earlier releases

The 0.4.0 release after TASK-048 added per-key budgets and the workspace cap
with migration `0010_rate_limit_windows`. It also changed client fields, word-start
matching and search fallback. All eight live smoke checks passed on that release.
Owner search later added `0011_owner_lookup`. See the [release history](development-history.md#task-048)
and [current limits](api.md#rate-limits-and-the-document-cap).

## Release and rotate

Run `make deploy` in a clean checkout. It archives the runtime files from HEAD,
copies the committed player and MP4s from `docs/demos` to `public/walkthroughs`,
exports locked runtime requirements and stages the pinned model from fastembed's
cache or Hugging Face. It checks all five SHA-256 digests before touching Neon.
`make migrate` applies pending SQL, then `make seed` with `SEED_MODEL_DIR` set to
the staged snapshot runs the API in process with real embeddings and local
summaries. Plain `make seed` still targets Compose. The in-process app takes its
settings from the release shell. The release variables above do not include
`SEARCH_API_API_KEYS`, so it runs keyless and spends no request budget. If the shell
or an ignored `.env` sets keys, the seed spends the first key's write budget in Neon:
26 of the 30 writes per minute on an empty database, and 8 per rerun, because each
client is posted once and answered `409`. A second seed in the same minute as the first full load
can therefore get `429`. Wait for the next minute before retrying.

Run one seed or release at a time. An interruption can leave committed migrations
and fixtures. After fixing the failed step, rerun the same command. Both seed paths
compare every client field and check each owned document by exact title and full
content. They create only missing fixtures and report verified counts. A seed
failure stops the release before publication. A later smoke test failure can mean
the new deployment is already live.

On a conflict, use the printed key to find the [fixture](../evals/datasets/search_golden.json).
Privately compare the client returned by `GET /clients/{id}` and the full list at
`GET /clients/{id}/documents` with that fixture. Check for edits and duplicates.
Preserve unrelated rows and consult the owner before reconciling differences.
For a local demo, a fresh disposable project also works. Never reset shared data
or run recovery experiments on Neon.

After `vercel deploy --prod`, the script checks that the new deployment is ready
in production and owns the configured alias before running `make test-live`. A
mismatch stops the release. Check project, team and domain assignments before
sending any credential.

To rotate, add a second key to `SEARCH_API_API_KEYS` separated by a comma, set
the local smoke key to the new value and deploy. Distribute it privately, remove
the old key from Vercel and deploy again. Confirm the old key now gives 401.
For a suspected leak, remove the old value immediately and restrict or delete
any older deployments still accepting it. Environment changes apply to new builds.

## Recover a release

Pause other releases. Record the failed stage and time. In the verified Vercel
team and project, identify the deployment that **currently owns the production
domain** and its predecessor from production history. Record immutable deployment
IDs, commit metadata, readiness and key generation labels from the private release
record. A commit can have several builds. If ownership is unclear, stop before
sending keys. Keep tokens, headers, connection strings and row contents private.

Independently verify the Neon project, branch and database used by the direct
and pooled connections. Inspect the migration ledger read-only.

```sql
SELECT version, applied_at FROM schema_migrations ORDER BY applied_at, version;
```

Record the last committed version. Compare the full list and SQL with the
migration files in both revisions. Check required tables, columns, constraints,
read and write paths and existing data. An unknown or missing migration needs
investigation. Health alone only proves database connectivity.

- **Before publication**, confirm the previous deployment still owns the alias
  and can run against the current schema. A failed migration rolls back its own
  transaction. Earlier migrations and partial seed writes persist. Diagnose the
  failed step, reconcile conflicts with the owner as [above](#release-and-rotate)
  and correct the input or code. Retry the normal manual release once safe.
  Expect 8 verified clients and 18 verified documents. Stop on any conflict.
- **After promotion**, a failed smoke test can leave the new revision serving.
  Check the expected smoke key generation against the deployment's own record.
  Verify effective access on the trusted alias. If only the test credential was
  stale, correct it privately and repeat the checks. If the deployment is wrong,
  **fix forward** with a corrected build using current keys and the applied schema.
- **Consider an earlier build** only if eligible, known good, pointed at the same
  database, compatible with the current schema and data, and verified to accept
  only the intended keys. Reject a retired credential, different schema or any
  uncertainty. [Vercel Instant Rollback](https://vercel.com/docs/instant-rollback)
  routes domains to an earlier build with its original environment. Project
  variable edits do not refresh it. Hobby limits rollback to the previous
  deployment. After rollback, domain auto-assignment stays off until promotion.

Routing cannot reverse Neon writes. Never reset shared data, remove ledger rows
or undo migrations to make an older build fit. Escalate data loss or incompatible
migrations separately to the database owner. After any correction, confirm the
alias and deployment ID again. Verify current-key 200 and retired-key 401 with
a protected GET, redirects disabled, then repeat `make test-live` on the verified
alias. Record statuses and check unrelated rows privately against prior evidence.

### Rehearse locally

From the repository root with Bash, OpenSSL and a local Docker Engine with
recent Compose supporting `!reset`, run

```bash
bash scripts/rehearse.sh
```

The [runner](../scripts/rehearse.sh) clears inherited settings, skips local
`.env` and creates a random [Compose project](../tests/recovery.yaml). Initial
image builds may download dependencies and model weights. Services use a private
network without published ports, three generated keys and one temporary Postgres
database. The [test](../tests/recovery.py) switches an in-memory alias among
three instances of the same image. It exercises the real migrator, in-process
seed, API and [eight local HTTP checks](../tests/live/checks.py). It never
runs the production deploy script or changes DNS. The project is removed on exit.

| Stage | Expected evidence |
|---|---|
| Conflict in a changed copy of the input | `r1` still active, all [migrations](../migrations/) applied, 2 fixture clients and 3 documents committed |
| Retry with original data | Creates 6 clients and 15 documents. Repeat creates zero, verifies all 8 and 18 |
| Alias moves to `r2` | First semantic check gets 401 with the current key. Probes identify an unintended key on `r2` and the retired key on `r1` |
| Recovery checks | Refuse `r1` and separately reject a candidate missing the latest migration. Both leave `r2` active |
| Corrected `r3` | Previous `r2`, current key 200, both other keys 401, all checks pass. The ledger and full-row hashes match the completed import |

One additional unrelated client and document bring totals to 9 clients, 19
documents and 19 chunks. Their hashes must survive **every** step. Expect
`1 passed` and two local semantic request timings. See [the recorded
run](development-history.md#task-023). This drill requires no hosted credentials.

## First production run

On 2026-12-12 Vercel reported 265.74 MB before optimization. The first live
health check took 0.37 s. The first authenticated search took 1.80 s and the
next took 0.11 s. These are individual client timings from a new deployment with
Neon recently seeded. They do not measure a simultaneous cold start. After idle,
Neon may need to wake up and a new worker loads its bundled model on first search.
Check [health](https://nevis-search-api.vercel.app/health) and run a keyed
search before a demo. If readiness returns 503, retry after a few seconds.

## Vercel embedding measurements

On 2026-12-12, a FastAPI probe on Vercel in `iad1` embedded `address proof` with
the production dependency set and no database calls. **Bundle the model** (D-041).
The function fits the [standard Python limit of 500 MB uncompressed](https://vercel.com/docs/functions/runtimes/python#controlling-what-gets-bundled)
and a new worker can load it without reaching Hugging Face.

| Model source | Uncompressed function files | First HTTP request | Python startup through first vector | Model load | Warm embed median (range) |
|---|---:|---:|---:|---:|---:|
| Bundled snapshot | 265.62 MB before optimization | 3.36 s | 1.14 s | 0.34 s | 17.04 ms (16.12–18.57), n=10 |
| Download to `/tmp` | 230.69 MB after optimization | 2.75 s | 1.78 s | 0.98 s | 17.58 ms (14.76–22.22), n=8 |

Vercel's build log reported 265.62 MB before it optimized the larger bundle.
The stages differ, so subtracting the rows would misstate the cost of the model.
The five snapshot files alone total 67,179,163 bytes. After optimization the
bundled function occupied 145,671,373 bytes in `/var/task`. A follow-up probe found
another 211,717,540 bytes of extracted packages in `/tmp/_vc_deps`. Adding both
directories would count the packaged dependencies twice. The download variant
kept its dependencies in `/var/task` (230,690,528 bytes including the probe) and
wrote 67,181,387 bytes to the model cache. Runtime counts sum regular file sizes,
excluding symlinks, with 1 MB = 1,000,000 bytes.

The first HTTP request was slower with the bundle even though model initialization
was faster. Each variant had just one first request from the client. This comparison
cannot predict tail latency. See the first production run above for full API timings.

### Repeat the comparison

1. Use a disposable staging directory with Python 3.12 in `.python-version`.
   From the repo root, redirect
   `uv export --locked --no-dev --no-emit-project --no-hashes --no-annotate --no-header`
   to its `requirements.txt`. The previews ran Python 3.12.16 and fastembed 0.9.1.
2. Expose one fixed-query FastAPI handler in `api/index.py`, rewriting `/(.*)`
   to `/api/index.py`. Initialize one `TextEmbedding` per worker on first use,
   with `model_name="BAAI/bge-small-en-v1.5"`, `threads=2` and an empty cache
   under `/tmp`. For the bundled run, also set `local_files_only=True` and
   `specific_model_path` to a directory of regular files copied from
   [the pinned Qdrant snapshot](https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q/tree/aa8f8b060edb00e03bfdd08813a2949946c8ba55).
   Copy `model_optimized.onnx`, `config.json`, `tokenizer.json`,
   `tokenizer_config.json` and `special_tokens_map.json`, dereferencing cache
   symlinks. Omit the directory and both options for the download run.
3. Use an established project with preview protection. Verify the target with
   `vercel inspect` before testing. On a new project the first deployment was
   assigned production despite `--target preview`. We deleted it without querying
   it and used static 404 placeholders with `--skip-domain` to verify preview routing.
4. Call each protected preview sequentially 11 times. Record curl's `time_total`
   for the first 200. With `time.perf_counter()`, measure from module entry through
   the first vector, time the model constructor separately and time consumption of
   `query_embed("address proof")` on warm requests. Require 384 values and unit
   norm within 0.001. Group by worker ID. The download run switched workers on
   request 10, so its last two requests were excluded from the first-worker figures.
5. Measure disk usage separately after timing. Check the build log and count
   files where the runtime actually loads the packages. Remove each disposable
   deployment by ID and revoke any temporary automation credential. We verified
   zero deployments and zero bypass credentials remained after the spike.
