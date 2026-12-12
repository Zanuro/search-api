# Deployment

## Try the reviewer API

Open [Swagger UI](https://zanuro-search-api.vercel.app/docs), click **Authorize**
and paste the key supplied privately. Open **GET /search**, choose **Try it out**,
set `q` to `NevisWealth` or `address proof` and click **Execute**. Each key allows
writes and reads across this shared workspace. Use fictional data only.

For read-only checks, set `SEARCH_API_LIVE_URL=https://zanuro-search-api.vercel.app`
and `SEARCH_API_LIVE_KEY` in your environment or ignored local `.env`. Run
`make test-live` after `make setup`. Use only the verified project alias with
no trailing slash. The tests reject non-HTTPS and non-Vercel origins and do
not follow redirects. Each GET has a 60-second timeout. The default test lane
excludes the `live` marker.

The eight checks cover public database readiness, Swagger with the header scheme,
separate 401 challenges for missing and invalid keys, both assignment examples,
semantic search and an unrelated query. A clean demo returns no results for
`quantum chromodynamics`. Check for added data before assuming a ranking failure.

The suite starts with two searches for `employee shares vesting`. Both must find
the seeded RSU grant in the first three results with no keyword match. The
nonblank summaries must match the document fetched by ID. The reported first and
repeat times include network latency. Worker idle time is unknown. The local p95
target is unchanged.

### Repeat the checks on a disposable stack

Run this in Bash with ports 58121 and 58122 free. It generates a temporary key,
uses loopback for all eight checks and removes only its own Compose project and
volume. It does not read the live settings.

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
   startup without both. Local and Compose auth remains optional. Leave
   `SEARCH_API_GROQ_API_KEY` unset for this deployment to keep summaries extractive.
   Setting it would send document text to Groq for new uploads.
4. Install Git, Bash, Make, uv, Python 3.12, `jq`, `shasum` and the Vercel CLI
   (tested with 50.17.1). Authenticate using `vercel login` and run `make setup`.
   Export the following variables from a secure shell or secret manager.
   The release script requires exported values. It does not source `.env`.

| Local release variable | Value |
|---|---|
| `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | Team and existing project IDs from Vercel settings |
| `SEARCH_API_DATABASE_URL` | **Direct** Neon URL for the same database and branch as production |
| `SEARCH_API_LIVE_URL` | Production origin, e.g. `https://zanuro-search-api.vercel.app` |
| `SEARCH_API_LIVE_KEY` | One accepted key for that deployment |

Keep secrets out of shell arguments, git, logs and screenshots. Use a dedicated release
shell. Never point a disposable test or evaluation database at Neon.

## Release and rotate

Run `make deploy` in a clean checkout. It archives the runtime files from HEAD,
exports locked runtime requirements and stages the pinned model from fastembed's
cache or Hugging Face. It checks all five SHA-256 digests before touching Neon.
`make migrate` applies pending SQL, then `make seed` with `SEED_MODEL_DIR` set to
the staged snapshot runs the API in process with real embeddings and local
summaries. Plain `make seed` still targets Compose.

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

## First production run

On 2026-12-12 Vercel reported 265.74 MB before optimization. The first live
health check took 0.37 s. The first authenticated search took 1.80 s and the
next took 0.11 s. These are individual client timings from a new deployment with
Neon recently seeded. They do not measure a simultaneous cold start. After idle,
Neon may need to wake up and a new worker loads its bundled model on first search.
Check [health](https://zanuro-search-api.vercel.app/health) and run a keyed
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
