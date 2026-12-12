# 0008. Evaluate search and generation with a separate advisory judge

- Status: accepted
- Date: 2026-12-12

## Context

The [golden metrics](../decision-log.md#d-034-search-eval-golden-queries-through-the-in-process-api-over-a-fresh-postgres-ranks-in-the-mixed-list)
check target ranks. They can miss irrelevant extra hits, misleading summaries and generic tags.

## Options

Manual review gives domain context but costs time on every variant. A model can compare every
case against its sources and flag evidence for review. Making it a CI gate would add external
credentials, cost and variable results to a repeatable check.

## Decision

Keep the existing gate. Opt in locally to a separate, tool-free Opus judge through a Protocol
and CLI adapter. Grade fresh untagged search results and generation in two independent batches.
Include positive and negative controls in each. Use the actual summarizer directly to isolate
model and prompt quality from retrieval and application fallback behavior.

## Consequences

The [reports](../evals/2026-12-12-judge.md) support paired review by case. Fixture changes
require reviewing the fictional data before updating the checksum. External calls consume
quota. Identical results can get different grades, and a passing control pair cannot certify
a judge's domain judgment. Keep the final decision with a human reviewer.
