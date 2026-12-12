# Deploy to Vercel + Neon with migrations, seed and live smoke tests

## Parent PRD
../.prds/004-deploy-and-submission.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
PRD 004 slice 3: Neon project (extensions enabled by migrations), `make migrate`/`make seed` against Neon, Vercel project with env vars (database URL, API keys, optional Groq key), `api/index.py` + `vercel.json` + `.vercelignore`, `scripts/deploy.sh` (`make deploy`: clean tree check, migrate, deploy committed HEAD, live tests), `make test-live` (marker `live`) and `docs/deployment.md` (setup, env vars, cold starts, rotating keys).

## Acceptance criteria
- [x] `make deploy` deploys HEAD; `make test-live` passes: `/health` 200 without key, `/search` 401 without key, `NevisWealth` → John Doe first and `address proof` → utility bill top 3 with key
- [x] Deployed Swagger UI works with the key
- [x] Re-running seed against Neon creates no duplicates
- [x] No secrets in the repo (grep check recorded); `docs/deployment.md` complete
- [x] Follow ready architecture decision note `Vercel + Neon deployment topology` in the parent PRD (decision, rationale and confirmation evidence)
- [x] Follow ready architecture decision note `Static API key for reviewers` in the parent PRD (decision, rationale and confirmation evidence)
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md` per the bounded boy-scout rule (`AGENTS.md` § Code Standards)
- [x] Error handling for this slice is complete: every failure path it introduces (bad input, vendor/runtime error, I/O or database error, malformed model output) is caught with a specific exception type, returned as an `application/problem+json` error with the right status (or a labelled startup message), logged without client PII, and covered by a failing-first test — no bare `except`, no swallowed errors, no stack traces in responses
- [x] Docs updated: README **Progress** row for this task (what now works + how to try it); any decision made or refined is added to `docs/decision-log.md` (new D-NNN entry, never edit history) and summarised in README **Key design decisions**; `docs/development-history.md` entry
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md` (the PR review rubric)

## Testing approach
- Write tests before implementation (red-green-refactor), one acceptance criterion at a time (`/tdd`).
- Tests should fail for the business intent in the acceptance criteria, not for incidental implementation shape.
- Use deterministic tools for deterministic checks: tests, typecheck, running the entry point (`make up` + curl), and inspecting persisted rows (`psql`).
- Shape modules first with `/python-design-patterns`; follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-017
- [x] TASK-018

## User stories addressed
- User stories #1, #4, #9, #10, #11, #12
