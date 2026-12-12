# PRD 004 — Deploy (Vercel + Neon), API-key access, submission package

Status: completed 2026-12-12 · Depends on: PRD 001, PRD 002 (PRD 003 optional) · Decisions: D-016, D-017,
D-019, D-024 · Requirements: `docs/SCOPE.md` R6, R7, R10, R12, R13

## Problem Statement

Reviewers want to try the API without cloning or running anything, using credentials we give them,
and to find in one place how to run it, what it does, example queries and responses, and why it was
built this way.

## Solution

Deploy the FastAPI app as a Vercel Python function backed by a Neon Postgres database (pgvector +
pg_trgm), seeded with the golden demo data, protected by an `X-API-Key` header. Prove the embedding
model fits Vercel's bundle limit before building the deploy. Finish with a submission package:
README examples captured from the live API, final API reference, decision summary, live smoke test
and a credentials hand-off that never lands in git.

## User Stories

1. As a reviewer, I want a public HTTPS URL for the API, so that I can try it immediately.
2. As a reviewer, I want an API key I pass in a header, so that I can call the protected
   endpoints from curl or Swagger.
3. As a reviewer, I want `/docs` (Swagger UI) on the deployed URL with an "Authorize" button for
   the key, so that I can explore interactively.
4. As a reviewer, I want the deployed instance pre-loaded with demo clients and documents, so that
   searches return something meaningful straight away.
5. As a reviewer, I want calls without a key or with a wrong key to get `401` problem+json, so that
   the auth behaviour is clear.
6. As a reviewer, I want `/health` reachable without a key, so that I can check the service is up.
7. As a reviewer, I want README examples of real search requests and responses (both brief
   examples, a typo, a paraphrase, a no-match), so that I can judge quality without running it.
8. As a reviewer, I want a short "Design decisions & trade-offs" section linking the decision log,
   so that I see the reasoning.
9. As a reviewer, I want the first request after idle to still succeed within a reasonable time,
   so that cold starts don't look like outages.
10. As the owner, I want `make deploy` to deploy the committed HEAD and run migrations on Neon, so
    that releasing is one command.
11. As the owner, I want `make test-live` to smoke-test the deployed API (health, auth, both brief
    examples), so that I know the demo works before sending it.
12. As the owner, I want secrets (Neon URL, API keys, Groq key) only in Vercel env vars and local
    `.env`, never committed, so that nothing leaks if the repo becomes public.
13. As the owner, I want a credentials hand-off note template outside git, so that I can send
    reviewers the URL and key safely.
14. As the owner, I want local and compose runs to keep working with no key configured, so that
    auth never gets in the way of development.

## Technical Context

- Vercel Python runtime serves ASGI apps; Python bundle limit 500 MB uncompressed (raised from
  250 MB; 5 GB large-functions beta) — see `docs/spikes/2026-12-11-search-engine-options.md`.
- fastembed + onnxruntime + numpy + tokenizers + PIL ≈ 148 MB; bge-small-Q model ≈ 67 MB.
- Neon Free: pgvector on all plans, pg_trgm and unaccent supported, 1 GB storage, scale-to-zero
  after 5 min idle.
- The reference project `Zanuro/support-intake-agent` deployed FastAPI on Vercel (prior art for
  `vercel.json`, `api/index.py`, `scripts/deploy.sh`); reuse its approach where it fits.
- Settings: `SEARCH_API_API_KEYS` (comma-separated), `SEARCH_API_DATABASE_URL` (Neon, pooled).

## Implementation Contract

- When `SEARCH_API_API_KEYS` is set, every endpoint except `/health`, `/docs`, `/redoc`,
  `/openapi.json` requires `X-API-Key`; comparison is constant-time; missing/invalid → `401`
  problem+json with `WWW-Authenticate: ApiKey`. When unset, auth is off (local/compose).
- OpenAPI declares the API-key security scheme so Swagger's Authorize works.
- Keys and connection strings never logged; `.env*` git-ignored; no secrets in `vercel.json`.
- Deployed DB schema = migrations at HEAD; seeding is idempotent (re-run does not duplicate
  clients — uses the 409 path or a pre-check).
- Model loading on cold start: bundled if it fits, else downloaded to `/tmp` once per instance
  (decision recorded after TASK-017).
- `make test-live` reads URL and key from env/`.env`, never from the repo.

## Implementation Decisions

- `web/auth` dependency applied at router level; health/docs routers excluded.
- `api/index.py` entry exposing the ASGI app; `vercel.json` routes all paths to it; `.vercelignore`
  keeps tests/docs/evals out of the bundle.
- `scripts/deploy.sh`: check clean tree, run migrations against Neon, `vercel deploy --prod`
  from the committed HEAD, run `make test-live`.
- `tests/live/` marker `live`, excluded from default runs.
- Submission: README sections (Quick start, API, Examples with real responses, Design decisions,
  Testing, Deploy), `docs/api.md` regenerated/updated from `/openapi.json`, `docs/deployment.md`.

## Architecture Decision Notes

### Vercel + Neon deployment topology
Status: ready
Archive action: create ADR if shipped

Decision:
Vercel Python function for the API, Neon Postgres for data (D-016).

Context:
Owner's choice; free tiers; same Postgres features as local.

Alternatives considered:
- Fly.io/Render container: no bundle limit, but owner prefers Vercel. AWS: more setup/cost.
- ES/OpenSearch on Vercel: not hostable there; managed options paid or tiny (D-024).

Consequences:
- Positive: HTTPS, zero-ops, free.
- Negative: cold starts (function + Neon scale-to-zero); bundle size pressure.
- Risks: model doesn't fit → TASK-017 fallbacks: `/tmp` download, slimmer deps, or container host.

Confirmation:
`make test-live` green; TASK-017 report in `docs/deployment.md` with measured bundle size and cold
start.

Missing info:
None

### Static API key for reviewers
Status: ready
Archive action: create ADR if shipped

Decision:
`X-API-Key` against configured keys, off when unset (D-017).

Context:
Brief asks for credentials; no user accounts exist.

Alternatives considered:
- OAuth2/JWT: no identity provider or users. Vercel password protection: breaks API clients.

Consequences:
- Positive: trivial for reviewers. Negative: shared secret, no per-user audit.
- Risks: key leak → rotate via env var; key never in git.

Confirmation:
Unit tests for 401/200 paths and the auth-off mode; live test checks 401 without key.

Missing info:
None

## Testing Decisions

- Unit: auth dependency (no key configured → open; missing/invalid/valid key; open paths stay
  open; constant-time compare used); OpenAPI includes the security scheme.
- Live (`make test-live`): `/health` 200 without key; `/search` 401 without key; brief examples
  with key return expected top hits; Swagger UI loads.
- Bundle spike: measured size + cold-start time recorded.
- The implementation must satisfy `.agents/docs/review.md` (standing criterion on every task).

## Task Planning Notes

1. Spike: can fastembed + model run in a Vercel Python function (size, cold start)? Decide bundle
   vs `/tmp` download; record in decision log. Do this first — it can change the deploy plan.
2. API-key auth (local, unit-tested; independent of the spike).
3. Deploy: Neon project + extensions + migrations + seed, Vercel project + env, `make deploy`,
   `make test-live`.
4. Submission package + broad regression: README examples from the live API, `docs/api.md`, design
   decisions section, credentials hand-off template (outside git), final full gate.

## Out of Scope

Custom domain, rate limiting, per-advisor auth, monitoring dashboards, CI-driven deploys.

## Further Notes

Before sending to reviewers: rotate the API key, warm the function and Neon with `/health`, and
decide whether to make the repo public (D-019).
