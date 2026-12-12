# 0006. Require a reviewer key on deployed data operations

- Accepted on 2026-12-12
- [PRD 004](../../.prds/004-deploy-and-submission.md), D-017, D-040 and D-042

## Context

Reviewers need access from Swagger and curl. Local reproduction must work without
credentials and the hosted instance must fail closed if configuration is missing.

## Options

User accounts would support individual permissions but require an identity provider.
Browser login would complicate curl. An API key works with both clients.

## Decision

Require one `X-API-Key` header for data operations in production. Compare key
digests in constant time. Keep health and documentation public. Allow overlapping
keys for [rotation](../deployment.md#release-and-rotate) and leave authentication
off locally when no keys are configured.

## Consequences

Each key grants read and write access to one shared workspace. Use fictional
data only and distribute keys privately. Revisit for individual auditing or
access boundaries. The [auth tests](../../tests/unit/test_auth.py) cover local
and keyed operation. The [startup tests](../../tests/unit/test_deployment.py)
check that production requires credentials.
