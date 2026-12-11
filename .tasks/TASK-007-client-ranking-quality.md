# Client ranking: typos, accents, tiers, description FTS

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 002 stories 2–6: trigram similarity for typos (`Jon Doe`), accent-insensitive matching via `unaccent` (`maria garcia`), full name in any order, description full-text matching (`vineyard`), and tiered scoring (exact email/name > prefix/substring > fuzzy > description). Adds the normalised search columns and trigram GIN indexes (migration).

## Acceptance criteria
- [ ] Golden client queries pass in the db lane: `client-typo`, `client-accent-insensitive`, `client-full-name`, `client-email-fragment`, `client-description`, `client-last-name-shared`
- [ ] Exact email or full-name match always outranks substring/fuzzy matches (ranker unit test with crafted candidates)
- [ ] `EXPLAIN` on the client candidate query shows index use on the seeded data (recorded in `Verified:`)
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
- [x] TASK-006

## User stories addressed
- User stories #2, #3, #4, #5, #6
