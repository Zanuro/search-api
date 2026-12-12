# PRD 005 — Reviewer demo reliability

Status: completed 2026-12-12 · Follows [PRD 004](004-deploy-and-submission.md) · Base `03cfcbd`

[Regression results](../docs/development-history.md#task-024) · Decisions D-044–D-046

## Problem Statement

The [requirements review](../docs/requirements-review.md) reproduced a successful seed
with three missing documents. A reviewer could miss the electricity bill even while
health checks pass. The owner needs to distinguish an incomplete dataset, a retrieval
failure and a failed release without changing the live workspace.

## Solution

Expand the existing read-only live checks, make interrupted demo imports recoverable,
and rehearse recovery from a failed release locally. Keep Vercel and free-tier Neon.

## User Stories

1. As a reviewer, I want working authentication and semantic search after idle time so that I can try the examples immediately.
2. As a reviewer, I want the summary in a search hit to agree with the document I open.
3. As the owner, I want to resume a partial seed without losing edits or duplicating documents.
4. As the owner, I want an ambiguous record to stop the release with a safe diagnostic so I can decide how to reconcile it.
5. As the owner, I want to tell which release and schema are active after a failure so I can choose a safe recovery path.
6. As the owner, I want a repeatable local recovery drill that verifies current access and preserves stored data.
7. As a maintainer, I want regression evidence for the entire flow so I can confirm that a clean clone and the hosted demo still work.

## Technical Context

[Deployment](../docs/deployment.md) uses a bundled model, a pooled runtime connection
and a direct connection for migrations and seeding. [Live tests](../tests/live/test_smoke.py)
run after the release script verifies the production alias. Compose and release seeding
share the [seed operation](../src/search_api/seed.py). At the base revision, a duplicate email
skipped the entire client. The evaluation runner expects a fresh database and must still reject
pre-existing fixtures.

## Implementation Contract

- Keep read-only checks bounded. Never log credentials, request headers, document content,
  full URLs containing search text or connection strings. Never follow redirects with keys.
- Match only unambiguous demo records. A coincident email or title alone cannot establish
  ownership. Preserve unrelated records, existing summaries, vectors and identifiers.
- A release must stop on unresolved missing data or conflicts. Count verified fixtures
  separately from newly created rows. Retrying a complete import must write nothing.
- Preserve the API contract, local keyless mode and production authentication. Public
  health and documentation stay available. Keep the existing quality targets.

## Implementation Decisions

Use the current command entry points and test lanes. Keep fixture comparisons pure and
transport at the existing boundary. Run failure exercises in disposable Compose projects.
Use existing production GETs only for final confirmation. No scheduled jobs are needed.

## Architecture Decision Notes

No new topology, service, public contract or access model is proposed. The accepted
[deployment](../docs/adr/0005-vercel-neon.md), [reviewer key](../docs/adr/0006-reviewer-keys.md)
and [storage](../docs/adr/0007-postgres-storage.md) decisions continue to apply.

## Testing Decisions

Start with failing behavior tests using controlled responses and the existing fakes.
Verify persistent outcomes against isolated Postgres and replay real searches through HTTP.
Keep Groq optional. Never use hosted data for destructive tests, migrations or recovery drills.
Apply the [review rubric](../.agents/docs/review.md) to every task.

## Task Planning Notes

TASK-021 extends live verification. TASK-022 repairs partial seeding independently.
TASK-023 uses both in a release recovery exercise. TASK-024 repeats the full regression.
Prioritize TASK-022 if a seed has already been interrupted.

## Out of Scope

Changing providers or plans, custom domains, paid monitoring, new auth schemes, production
rollback or reseeding, automatic deployments and revisions to the client response schema.

## Further Notes

The demo contains fictional records in a shared workspace. The assignment's deployment
bonus is already demonstrated. These are follow-ups for repeated releases.
