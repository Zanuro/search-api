# Groq summarizer (gpt-oss) with timeout and extractive fallback

## Parent PRD
../.prds/003-document-summaries.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
PRD 003 slice 2: `GroqSummarizer` calling Groq's OpenAI-compatible chat completions with `openai/gpt-oss-20b` (configurable), JSON output validated by Pydantic, content truncated to the configured max; `FallbackSummarizer` falls back to extractive on timeout, HTTP error, invalid JSON or schema violation and logs the reason without content; settings `SEARCH_API_GROQ_API_KEY`, `SEARCH_API_SUMMARY_MODEL`, `SEARCH_API_SUMMARY_TIMEOUT_S`, `SEARCH_API_SUMMARY_MAX_INPUT_CHARS`; `.env.example` updated.

## Acceptance criteria
- [x] With a key set, creating a golden document returns `summary_source: "llm"` and a faithful summary (integration test, skips cleanly without a key)
- [x] Timeout, 5xx, invalid JSON and schema-violating output each → `201` with `summary_source: "extractive"` (unit tests with httpx mock transport / scripted Fake)
- [x] Prompt-injection document ("ignore previous instructions…") yields schema-valid output or fallback; document text is only in the user role (prompt test pins instructions)
- [x] API key and document content never appear in logs (test with caplog)
- [x] Follow ready architecture decision note `Groq-hosted open model with extractive fallback` in the parent PRD (decision, rationale and confirmation evidence)
- [x] Follow ready architecture decision note `Summaries computed at ingest, synchronously` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-013

## User stories addressed
- User stories #3, #4, #5, #8, #9, #10, #11
