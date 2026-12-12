# Enrichment tags from the LLM feed lexical search (eval-gated)

## Parent PRD
../.prds/003-document-summaries.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 003 slice 3: the Groq call also returns document type/purpose tags (≤ 8, ≤ 40 chars, lowercase); tags are stored and indexed in `search_tsv` at weight B; `make eval` run with and without tags; keep the feature only if it does not reduce MRR/recall (decision-log entry either way).

## Acceptance criteria
- [ ] With a key, the seeded utility bill gets tags including a proof-of-address purpose
- [ ] Tags are searchable (db lane test with tags set directly, no network)
- [ ] Eval comparison (with vs without tags) committed under `docs/evals/` and decision recorded (keep or drop)
- [ ] Without a key, tags are empty and search behaves exactly as before (regression test)
- [ ] Follow ready architecture decision note `Enrichment tags indexed for search` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-011
- [ ] TASK-014

## User stories addressed
- User stories #6, #12
