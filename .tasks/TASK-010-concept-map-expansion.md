# Concept-map query expansion: address proof finds the utility bill

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 002 story 8: a curated, versioned wealth/KYC concept map (proof of address, proof of identity, proof of income, source of wealth/funds, risk profile, estate planning… — phrase-level, directional purpose → evidence documents) expands the lexical tsquery; expansions are weighted below original terms and reported in `matched_terms`.

## Acceptance criteria
- [ ] Brief example: `GET /search?q=address proof` returns the utility-bill document (`jd_utility`) in the top 3 (hard assertion, db lane) and `matched_terms` shows the expansion that hit (e.g. `utility bill`)
- [ ] Golden queries `doc-proof-of-residence`, `doc-identity`, `doc-income`, `doc-source-of-wealth` pass
- [ ] Unrelated queries are not expanded (unit tests per concept group, phrase boundaries, case/whitespace)
- [ ] `make eval` report committed showing before/after vs the TASK-009 baseline
- [ ] Follow ready architecture decision note `Curated wealth/KYC concept map for query expansion` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Hybrid retrieval with RRF fusion` in the parent PRD (decision, rationale and confirmation evidence)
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
- [ ] TASK-009

## User stories addressed
- User stories #8, #12, #21
