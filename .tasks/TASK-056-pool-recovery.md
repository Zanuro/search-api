# Recover stale connections on checkout

## Parent PRD
Owner follow-up to PRD 006 and TASK-050.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## Acceptance criteria
- [x] Terminate an idle backend on disposable Postgres and verify recovery on the next borrow, bounded outage behavior and latency.
- [x] Red-green tests, local and Docker checks, decision and verification notes.
