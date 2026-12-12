# 0005. Deploy on Vercel with Neon Postgres

- Accepted on 2026-12-12
- [PRD 004](../../.prds/004-deploy-and-submission.md), D-016, D-041 and D-042

## Context

Reviewers need a hosted API with the same search features as Compose. The embedding
model must fit the function bundle and load when a worker starts.

## Options

A container host would remove function size pressure but require another hosting
setup. Downloading weights on demand adds a network dependency during startup.
The [Vercel preview](../deployment.md#vercel-embedding-measurements) fit with bundled
weights and loaded them in 0.34 seconds.

## Decision

Serve FastAPI on Vercel with the pinned model and a pooled Neon connection. Run
migrations and in-process seeding over a direct connection during [release](../deployment.md#release-and-rotate).
The deploy script verifies the model checksums and the production alias.

## Consequences

The database supports the same extensions as local Postgres. Idle workers and
Neon can both need time to resume. A failed release can leave applied migrations.
Check [first-request measurements](../deployment.md#first-production-run) and
run the [live smoke suite](../../tests/live/test_smoke.py) after each release.
