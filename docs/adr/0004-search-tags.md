# 0004. Index document type and purpose tags in keyword search

- Accepted on 2026-12-12
- [PRD 003](../../.prds/003-document-summaries.md), D-009 and D-039

## Context

Advisors can ask for the purpose a document serves. The curated concept map covers
familiar examples, but an unfamiliar document type may still serve a known purpose.

## Options

The concept map alone is predictable and works offline. A separate classifier can
supply additional terms at the cost of another request. The summary model already
receives the document body and can propose short type and purpose phrases.

## Decision

Use the single bounded call in [ADR 0003](0003-groq-summaries.md). Validate both fields
together and store up to eight lowercase tags of at most 40 characters each. Use weight B
in the generated English search vector, between title A and content C. Keep embeddings
based on the original title and content. Extractive summaries have no tags.

## Consequences

The API can explain matches on generated terms through `matched_fields` and highlights.
Generated purposes can be wrong and can change rankings. Search works without a key
and old records retain their original tags until replaced.

## Confirmation

The [comparison](../evals/2026-12-12-search-tags.md) checks recall and MRR on the same
queries with zero and full coverage. The [candidate contract](../../tests/contracts/document_candidates.py)
checks tag-only matches and the relative weights. [Real Groq tests](../../tests/integration/test_groq.py)
check that the utility bill gets a proof-of-address purpose.
