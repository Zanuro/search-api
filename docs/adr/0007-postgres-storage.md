# 0007. Keep records and search indexes in Postgres

- Accepted on 2026-12-12
- [PRD 001](../../.prds/001-core-api-and-storage.md), D-002, D-013 and D-024

## Context

A new document should be searchable immediately. Reviewers need to reproduce the
stack with Docker Compose and no service credentials.

## Options

[Dedicated search engines](../spikes/2026-12-11-search-engine-options.md) offer
more ranking tools but introduce another process and a second copy of the data.
SQLite would require different retrieval implementations for local and hosted use.

## Decision

Use Postgres for clients, documents and embedding chunks. Use parameterized SQL
through async psycopg and versioned [SQL migrations](../../migrations/). Keep a
document and its vectors in the same transaction. Generated columns maintain the
text indexes during writes.

## Consequences

The database enforces client references and case-insensitive email uniqueness.
Search relies on Postgres extensions and the team maintains SQL and row mappings.
The [database tests](../../tests/db/) exercise migrations, rollback, repository
contracts and search on a disposable Postgres instance.
