# 0009. Page inventories and bound hybrid search

- Status accepted
- Date 2026-12-12

## Context

A single client could return every full document. A search limit of 100 could
only retrieve 50 matching clients. A caller needs stable pages and predictable
response sizes. This revises the original 50-candidate setting in ADR 0001.

## Options and decision

An offset drifts on inserts and asks the database to discard preceding rows.
Use keyset pagination for inventories and client-only search. Document pages use
the existing owner, timestamp and UUID index. Client queries rank matching
rows by tier, fuzzy similarity within the fuzzy tier, time and UUID. The database
still computes relevance on broad matches. Reindex walks 256 IDs per transaction,
releasing connections before inference. Newly uploaded documents index themselves.

Fusing arbitrary slices changes reciprocal ranks and normalization. Compute a
fixed window on each request. Take up to 120 per channel (semantic passages
before deduplication) and expose the best 200 combined hits at most. A digest
binds the offset to query, filter and ordered identifiers. Reject a changed window
with 422. No per-worker session storage or cross-request transaction is needed.

## Consequences

The v0.2 default inventory is a page. Existing consumers must follow the header.
All positions are untrusted, typed and length limited. The checksum detects
mistakes. Authentication and owner predicates apply on every page independently.
A page may end early to respect the response size budget. Approximate neighbors
can change after writes. For exhaustive document export walk the client inventory.
Revisit materialized search sessions if deeper relevance browsing becomes necessary.
