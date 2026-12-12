# Audit and benchmark deterministic evaluation

## Parent PRD
Ad-hoc follow-up to TASK-009 and TASK-025.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Verify the scorers independently of model grades. Benchmark fixed inputs before and after each correction.

## Acceptance criteria
- [x] Check mixed-list ranks, typed expectations, empty cases, duplicates and per-metric denominators against D-034.
- [x] Add independent fact and tag checks with explicit coverage, omissions and review flags.
- [x] Benchmark positive and corrupted cases, repeat the real search run and replay the recorded variants without judge calls.
- [x] Verify with red-green tests, local and Docker gates, documentation and review.

## Blocked by
None.
