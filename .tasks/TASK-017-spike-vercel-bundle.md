# Spike: fastembed + bge-small in a Vercel Python function (size, cold start)

## Parent PRD
../.prds/004-deploy-and-submission.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 004 slice 1, risk first: deploy a throwaway Vercel preview of a minimal ASGI endpoint that loads the fastembed model and embeds a query. Measure uncompressed bundle size, cold-start time and warm latency; try bundling the model vs downloading it to `/tmp` at cold start. Record results in `docs/deployment.md` and a decision-log entry choosing the approach (or a fallback from D-016).

## Acceptance criteria
- [ ] Measured: bundle size (MB), cold start (s), warm embed latency (ms) for the chosen approach — recorded with how they were measured
- [ ] Decision-log entry: bundle vs `/tmp` download vs fallback host, with the numbers
- [ ] Throwaway preview deployment deleted afterwards; no secrets committed
- [ ] Follow ready architecture decision note `Vercel + Neon deployment topology` in the parent PRD (decision, rationale and confirmation evidence)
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
- [x] TASK-018

## User stories addressed
- User stories #1, #9
