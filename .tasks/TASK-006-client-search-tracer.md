# Client search tracer: GET /search finds NevisWealth by email domain

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
First `/search` slice (PRD 002 § Task Planning Notes 1): `q` validation (required, trimmed, 1–200 chars → else 422), case-insensitive substring matching over client first/last/full name, email split into local part and domain words, and description; returns the typed-hit array (`type: "client"`, `score`, `matched_fields`, `matched_terms`, `client`). Adds the search service, query normalizer (pure), a client candidate repository (in-memory + Postgres) and the ranker skeleton (pure).

## Acceptance criteria
- [ ] Brief example: after `make seed`, `GET /search?q=NevisWealth` returns John Doe as the first hit with `matched_fields` containing `email` (hard assertion in the db lane)
- [ ] `q` missing, blank or > 200 chars → `422` problem+json; odd input (quotes, `%`, `_`, emoji, SQL-ish text) never 500s and never matches everything
- [ ] Response items follow the PRD 002 contract and the OpenAPI schema documents them
- [ ] Normalizer and ranker have pure unit tests; client candidate repository has contract tests (in-memory + Postgres)
- [ ] Follow ready architecture decision note `Search response: typed hits in a top-level array; cross-type merge by normalised score` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Retrieval in SQL, ranking in pure Python` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Client matching by substring, trigram and description FTS` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-005

## User stories addressed
- User stories #1, #2, #10, #12, #16, #21
