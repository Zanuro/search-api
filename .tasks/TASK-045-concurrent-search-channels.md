# Run the search channels concurrently

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [x] In Progress
- [x] Done

## What to build
Audit finding N5 and search-lab experiment E2. `search/service.py` runs the client lookup, the document lexical lookup and embed-then-nearest one after another, so a mixed search costs their sum and on Neon that is several sequential round trips. Run them with `asyncio.gather` (each on its own pooled connection). Search-lab numbers at 5k clients / 20k documents: mixed p50/p95 19.5/48.6 → 10.6/40.0 ms; throughput with 4 workers 124 → 167 req/s. The E2 diff is on local branch `perf/search-experiments`.

## Acceptance criteria
- [x] A unit test proves the channels overlap (e.g. fakes that wait on each other) and results are identical to the sequential order
- [x] Error mapping unchanged: a connection loss in any channel → 503; TASK-042's degraded path still works
- [x] Before/after latency recorded in the PR (local Postgres, golden data and, if feasible, the search-lab generator)
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-044

## User stories addressed
- User stories #1
