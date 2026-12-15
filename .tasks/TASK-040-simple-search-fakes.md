# Make the search fakes scripted, and test matching in Postgres only

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
PRD 006 item 6. The in-memory search adapters (`search/in_memory.py`, `search/in_memory_documents.py`, `search/trigram.py`) re-implement FTS and trigram matching, and their docstrings list where they differ from Postgres. Keep the ports and a Fake (non-negotiable 5), but make the Fake return candidates the test supplies, so unit tests cover ranking, fusion, paging and the HTTP layer, and matching is covered only by `tests/db/` against real Postgres. Move any matching assertion that only the fake exercised into `tests/db/`, so no coverage is lost.

## Acceptance criteria
- [x] `trigram.py` and the FTS imitation are deleted; the fakes are under ~60 lines in total — 84 code lines (149 physical, was 276): ~55 for scripting, ordering and semantic `nearest`, ~30 for the fakes-mode substring fallback D-063 keeps for local demos
- [x] Every matching behaviour previously asserted against the fake is asserted in `tests/db/` (list the moved cases in the PR)
- [x] The brief's two examples stay pinned at unit (through scripted candidates), db and e2e level
- [x] A D-NNN entry records the testing choice (fake scope vs Postgres-only matching)
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-039

## User stories addressed
- User stories #6
