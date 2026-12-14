# 0012. Require stronger similarity to add documents beside keyword hits

Accepted 2026-12-14. Supersedes the single cutoff in [ADR 0001](0001-hybrid-document-search.md).
The fusion formula, index and embedding model stay the same.

## Context

A query for address evidence returned a mailing policy. An owner search for
residence verification placed a residence permit above the owner's water bill.
Both records cleared the original 0.67 cosine threshold.

## Decision

Keep 0.67 for a search with no keyword hits and for documents found by both
channels. When keywords or an expanded phrase already match a document, require
0.75 cosine similarity before adding another document from semantic search alone.
Apply this check before assigning ranks so a discarded passage takes no position.

## Alternatives and consequences

The [comparison](../evals/075-results.md) found that 0.70 still admitted the
residence permit. Disabling semantic retrieval would also lose useful matches
like the RSU grant for `employee shares vesting`. A higher global threshold
would discard weak corroboration and narrow searches that depend on vectors alone.

An extra relevant paraphrase can now disappear when another document matches
keywords. Retest on independent portfolios with several relevant documents per
query, especially after changing the model. Similarity indicates relevance only.
An advisor still needs to check what the source proves.
