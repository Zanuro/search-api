# Faster document ingest

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [ ] In Progress
- [ ] Done

## What to build
Search-lab finding: a document costs about 57 ms per 200-word chunk to embed (5k words 1.8 s, 15k words 5.5 s) with ONNX `threads=2` hard-coded in `embeddings/fastembed.py`; `threads=8` made a chunk 22 ms. The summary also runs before embedding instead of alongside it in `DocumentService.create`. Make the embedding thread count a setting (default from CPU count, capped; Vercel stays safe), and run summary and embedding concurrently. Keep the one-transaction write.

## Acceptance criteria
- [ ] Embedding threads come from settings with a safe default; invalid values fail at startup with a labelled message
- [ ] Summary and embedding run concurrently; a failing summary still falls back to extractive and a failing embedder still fails the create with the existing error
- [ ] Before/after ingest timing for a 1k- and 5k-word document recorded in the PR
- [ ] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [ ] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [ ] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); README and `docs/api.md`/`docs/architecture.md` where behaviour or layout changed
- [ ] `make check && make test` green locally **and** `make docker-test` green; `make test-db` green when SQL or migrations were touched
- [ ] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Tests fail for the business intent, not for a mock shape.
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [ ] TASK-046

## User stories addressed
- User stories #-
