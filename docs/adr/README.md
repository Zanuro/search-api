# Architecture Decision Records

One file per decision: `NNNN-short-title.md`, numbered in order, never edited after acceptance —
supersede with a new ADR instead.

```markdown
# NNNN. Title

- Status: proposed | accepted | superseded by NNNN
- Date: YYYY-MM-DD

## Context
What forces the decision (requirement, constraint, risk).

## Options
- A — pros / cons
- B — pros / cons

## Decision
What we chose and why.

## Consequences
What gets easier, what gets harder, what we must watch.
```

## Index

[0001. Combine lexical and semantic document search with reciprocal rank fusion](0001-hybrid-document-search.md) · accepted (top document score with agreement lowered from 1.0 to 0.7 by D-064)

[0002. Compute document summaries during upload](0002-summaries-at-ingest.md) · accepted

[0003. Use a Groq-hosted open model with extractive fallback](0003-groq-summaries.md) · accepted

[0004. Index document type and purpose tags in keyword search](0004-search-tags.md) · accepted

[0005. Deploy on Vercel with Neon Postgres](0005-vercel-neon.md) · accepted

[0006. Require a reviewer key on deployed data operations](0006-reviewer-keys.md) · accepted (per-key request budgets added by D-069)

[0007. Keep records and search indexes in Postgres](0007-postgres-storage.md) · accepted

[0008. Evaluate search and generation with a separate advisory judge](0008-advisory-judge.md) · accepted

[0009. Page inventories and bound hybrid search](0009-pagination.md) · accepted (client-only search cursor superseded by D-062)

[0010. Choose one summarizer for each environment](0010-summary-profiles.md) · accepted (supersedes provider selection in 0003)

[0011. Run file imports on the existing API and PostgreSQL](0011-file-imports.md) · accepted

[0012. Require stronger similarity to add documents beside keyword hits](0012-semantic-evidence.md) · accepted (supersedes the single cutoff in 0001)
