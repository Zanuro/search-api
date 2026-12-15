# Serve keyword results when the embedding model is unavailable

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Audit finding N2. When the embedding model fails, a default `/search` returns 503 (`search/service.py:67`, tested in `tests/unit/test_embedding_errors.py:64`) although client and keyword results are already computed; only `type=client` works. Return the client and lexical document results, mark the response with a header such as `X-Search-Degraded: semantic`, and log the degradation. Document creation keeps failing closed (a document without vectors would be unsearchable semantically); state that.

## Acceptance criteria
- [x] With the embedder failing, `GET /search?q=NevisWealth` → 200 with the john.doe client first and `X-Search-Degraded: semantic`; `address proof` → the utility bill via the concept map
- [x] With the embedder healthy, no degraded header
- [x] The behaviour is documented in `docs/api.md` (header) and a D-NNN entry supersedes the fail-closed search choice
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-041

## User stories addressed
- User stories #3
