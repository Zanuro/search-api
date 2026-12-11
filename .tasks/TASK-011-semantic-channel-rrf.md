# Semantic channel: local embeddings, chunks, pgvector, RRF fusion, relevance floor

## Parent PRD
../.prds/002-hybrid-search.md

## Status
- [ ] Todo
- [ ] In Progress
- [ ] Done

## What to build
PRD 002 stories 9, 15, 18, 23, 24: `Embedder` port with fastembed `BAAI/bge-small-en-v1.5` adapter and a deterministic Fake; chunker (~200 words, ~40 overlap, title prepended); `document_chunks` with `vector(384)` + HNSW cosine index (migration); chunks embedded in the same transaction as document create; semantic candidates (best chunk per document); RRF fusion (k=60) with the lexical channel and a relevance floor tuned on the golden set; `make reindex`; model baked into the runtime Docker image.

## Acceptance criteria
- [ ] Golden `doc-paraphrase-stock` (`employee shares vesting` → RSU letter) and `doc-estate`, `doc-risk` pass via the integration lane with the real model
- [ ] `no-match` (`quantum chromodynamics`) returns `[]` (floor), and both brief examples still pass
- [ ] `make eval` meets `docs/SCOPE.md` targets (recall@5 ≥ 0.9, MRR ≥ 0.7, client top-1 ≥ 0.9) or the gap is recorded with a decision-log entry; report committed
- [ ] Floor value and any tuning recorded as a decision-log entry with before/after numbers
- [ ] `docker compose up` works offline after the image is built (model not downloaded at runtime)
- [ ] Unit lane uses only the Fake embedder (no model download in `make test`); chunker and RRF are pure and unit-tested
- [ ] Search p95 < 300 ms on the seed data with a warm model (measured and recorded)
- [ ] Follow ready architecture decision note `Hybrid retrieval with RRF fusion` in the parent PRD (decision, rationale and confirmation evidence)
- [ ] Follow ready architecture decision note `Local embeddings with fastembed bge-small` in the parent PRD (decision, rationale and confirmation evidence)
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
- [ ] TASK-010

## User stories addressed
- User stories #9, #15, #17, #18, #22, #23, #24
