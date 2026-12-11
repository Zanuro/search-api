# Summaries: Summarizer port + extractive summary on every document

## Parent PRD
../.prds/003-document-summaries.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 003 slice 1: `Summarizer` port returning a typed result (`summary`, `tags`, `source`), `ExtractiveSummarizer` (deterministic lead sentences ≤ ~300 chars) and `FakeSummarizer`; documents store and return `summary`, `summary_source`, `tags` (migration); search document hits include `summary`.

## Acceptance criteria
- [ ] Creating a document returns `summary` (non-empty for non-empty content) and `summary_source: "extractive"` when no Groq key is set
- [ ] `GET /documents/{id}` and search hits include the summary
- [ ] Extractive summarizer unit tests: sentence boundaries, very short and very long content, unicode
- [ ] Existing documents get summaries via a backfill (part of `make reindex` or a migration step) — verified on seeded data
- [ ] Follow ready architecture decision note `Summaries computed at ingest, synchronously` in the parent PRD (decision, rationale and confirmation evidence)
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
- User stories #1, #2, #3, #7, #11
