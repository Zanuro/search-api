# Document keyword search: FTS, highlights, mixed results, type and limit

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 002 story 7, 10, 11, 13, 14: documents enter `/search` through the lexical channel — generated `search_tsv` (title A, content C; `english` config) with a GIN index, ranked FTS candidates, `ts_headline` highlight snippet, `content_preview`, `client_id`; results merged with client hits by normalised score (D-011); `type` filter and `limit` (1–100, default 20).

## Acceptance criteria
- [ ] `GET /search?q=cap table` returns the cap-table document first with a highlight containing the match
- [ ] `GET /search?q=Rossi` lists Sofia Rossi (client) before her documents; `type=document` returns only documents; `limit=1` returns one item; bad `type`/`limit` → 422
- [ ] Document hits include `client_id`, `content_preview` (≤ 300 chars) and `matched_fields`, not the full content
- [ ] A document created via the API is searchable in the very next request (test)
- [ ] Ranker unit tests cover cross-type merge, ties and limits
- [ ] Follow ready architecture decision note `Search response: typed hits in a top-level array; cross-type merge by normalised score` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Retrieval in SQL, ranking in pure Python` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md` per the bounded boy-scout rule (`AGENTS.md` § Code Standards)
- [ ] Error handling for this slice is complete: every failure path it introduces (bad input, vendor/runtime error, I/O or database error, malformed model output) is caught with a specific exception type, returned as an `application/problem+json` error with the right status (or a labelled startup message), logged without client PII, and covered by a failing-first test — no bare `except`, no swallowed errors, no stack traces in responses
- [ ] Docs updated: README **Progress** row for this task (what now works + how to try it); any decision made or refined is added to `docs/decision-log.md` (new D-NNN entry, never edit history) and summarised in README **Key design decisions**; `docs/development-history.md` entry
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md` (the PR review rubric)

## Testing approach
- Write tests before implementation (red-green-refactor), one acceptance criterion at a time (`/tdd`).
- Tests should fail for the business intent in the acceptance criteria, not for incidental implementation shape.
- Use deterministic tools for deterministic checks: tests, typecheck, running the entry point (`make up` + curl), and inspecting persisted rows (`psql`).
- Shape modules first with `/python-design-patterns`; follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-007

## User stories addressed
- User stories #7, #10, #11, #13, #14, #18
