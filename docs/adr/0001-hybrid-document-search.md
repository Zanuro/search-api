# 0001. Combine lexical and semantic document search with reciprocal rank fusion

- Status: accepted
- Date: 2026-12-12
- Source: [PRD 002](../../.prds/002-hybrid-search.md), [TASK-010](../../.tasks/TASK-010-concept-map-expansion.md)
  (`5aa4be5`) and [TASK-011](../../.tasks/TASK-011-semantic-channel-rrf.md) (`72d7489`).
  [D-036](../decision-log.md#d-036-hybrid-document-retrieval-and-cross-type-scores) records the tuning.

## Context

An advisor looking for “address proof” expects a utility bill. The
[embedding spike](../spikes/2026-12-11-embedding-models.md) found that similarity alone
missed this connection. The [lexical search with concept expansion](../evals/2026-12-12-search-concept-map.md)
found the bill but missed the RSU grant for “employee shares vesting”.

## Options

- A single channel is simpler to operate but misses one of these cases.
- A weighted sum requires calibrating full-text scores against cosine similarities.
- Reciprocal rank fusion uses each result's position, so both channels can contribute
  without sharing a scoring scale. It requires two retrieval queries.

## Decision

Postgres retrieves documents by English full-text search over title and content, with
curated phrases for evidence of a stated purpose. It also retrieves the nearest passages
using pgvector and local bge-small embeddings. Each document contributes its best
passage. Keep semantic matches with cosine similarity of at least 0.67. When a purpose
has extra context such as a year, require a lexical match too.

The [Python ranker](../../src/search_api/search/ranker.py) adds `1 / (60 + position)` per
channel, starting at position 1 and sharing positions on ties. The top document scores
1.0 if any document appears in both channels, otherwise 0.4. Scale the rest proportionally.
Merge with clients by score, putting clients first on ties. Prefer lexical evidence for
the displayed snippet.

## Consequences

The API can explain a purpose match through `matched_terms` and still find a paraphrase
without a literal match. Each document search incurs local inference and both database
queries. A long document can occupy several of the 50 nearest passage slots. Recheck
the candidate pool and threshold on longer documents and new paraphrases when the
corpus or embedding model changes.

## Confirmation

[Real-model integration tests](../../tests/integration/test_embeddings.py) check both
assignment examples, the RSU letter and the empty result for an unrelated query.
The [PRD 002 regression](../evals/2026-12-12-search-prd-002.md) passed 18/18 queries.
The same small dataset informed tuning, so accuracy on unseen queries remains unknown.
