# PRD 006 — Post-audit precision and simplicity

Status: completed 2026-12-12 · Follows [PRD 005](005-hosting-reliability.md) · Base `05c3b1e`

Decisions D-058 onwards · Source: the 2026-12-12 pre-submission audit (requirements, docs and code review)

## Problem Statement

The pre-submission audit found every requirement of the brief met. It also found three precision
problems and three places where the code is harder to read than the problem needs:

1. Client search ranks any substring at 0.8. `q=a` returns every client, and `q=ann` returns
   Joanna and Hannah above real description matches.
2. Every `psycopg.Error` becomes `503 Service unavailable`. A SQL bug looks like an outage and
   invites the client to retry.
3. The 1.6k-line evaluation package (Opus judge, Groq holdout) lives under `src/search_api` and
   ships in the runtime image.
4. Search has two cursor models: a keyset cursor for `type=client` and a window cursor for
   mixed and document search.
5. API-key auth is a custom `APIRoute` subclass that checks the key twice per POST.
6. The in-memory search fakes re-implement Postgres FTS and trigram matching, so unit tests pin
   behaviour that production never runs.

A grader judges correctness, clarity and simplicity. Each item costs points on one of those.

## Solution

Six small tasks, one PR each, in this order: 035 → 036 → 037 → 038 → 039 → 040.

## User Stories

1. As an advisor, a one- or two-letter query does not flood results with every client.
2. As an advisor, typing the start of a name ("ann") finds Ann/Annabel before unrelated clients
   that merely contain the letters.
3. As an operator, a SQL or data error shows up as a 500 with a log line, not as a retryable 503.
4. As a reviewer, the runtime package contains only the API. Tooling sits outside it.
5. As a reviewer, I read one pagination rule and one auth mechanism, each in one place.
6. As a maintainer, search matching is tested where it runs (Postgres). The fakes stay simple.

## Implementation Contract

- The brief's two examples never regress: `NevisWealth` → the john.doe client first, and
  `address proof` → the utility-bill document. `make eval` recall and MRR must not drop, and
  ranking changes commit a before/after report under `docs/evals/`.
- The public contract stays: `/search` returns a JSON array, paging uses `X-Next-Cursor`, and
  the error bodies are RFC 9457 problem+json. Old cursors can be rejected with 422.
- Non-negotiable 5 (port + fake) still applies. Fakes become simpler, not absent.
- Every choice between alternatives gets a D-NNN entry. A superseded decision gets a superseding
  entry and is never edited.

## Architecture Decision Notes

No new service or topology. D-006 (client tiers) is refined by TASK-038. The cursor decisions
for search are superseded by TASK-039. The auth mechanism of ADR 0006 keeps its contract (an
`X-API-Key` header, 401 problem+json, `/health` and docs open). Only its implementation changes.

## Additions (2026-12-12)

The requirements review and the search lab (5k clients, 20k documents, local branch
`perf/search-experiments`) added tasks 041–048:
- 041: client identifier matches always outrank documents (the NevisWealth example).
- 042: degraded search when the embedding model is down.
- 043: the brief's field shapes for `social_links`, `email` and `description`.
- 044: a per-key rate limit and a document cap, both in Postgres (owner decision; Groq stays off on the hosted demo).
- 045: search channels run concurrently.
- 046: concept-map gaps, checked on held-out queries.
- 047: faster ingest.
- 048: submission docs.
- 049: an embedding-model benchmark, including multilingual models (owner request).
- 050: an extended query set, an Opus 5.5 judgement of all three sets and English-only language
  guidance (owner request, after the 0.4.0 release).

Order: 038 → … → 047 → 049 → 048.
