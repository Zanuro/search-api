# What do embeddings add?

On 2026-12-13 we ran each suite twice per mode against newly seeded PostgreSQL
databases. The two runs of each mode agreed on every query. Both modes use the same
concept map, client matching and scoring rules. Hybrid adds semantic passage retrieval
and merges ranks. Both use the same seed pipeline, including document embeddings.

| Regression set | Keyword with purpose expansion | Hybrid | Document recall@5, keyword / hybrid |
|---|---|---|---|
| Golden | [17/18](061-keyword-golden.md) | [18/18](061-hybrid-golden.md) | 0.89 / 1.00 |
| Previously held out | [16/17](061-keyword-heldout.md) | [17/17](061-hybrid-heldout.md) | 0.94 / 1.00 |
| Extended | [38/40](061-keyword-extended.md) | [40/40](061-hybrid-extended.md) | 0.87 / 0.97 |
| Strict mixed results | [20/20](061-keyword-relevance.md) | [20/20](061-hybrid-relevance.md) | No document-only queries |

**Keep hybrid as the default.** It passed 95/95 cases. Keyword passed 91/95, including
both examples in the assignment. Hybrid recovered the RSU grant for
`employee shares vesting`, the tenancy agreement for `lease agreement`, the payslip
for `salary evidence` and the tax return for `tax documents`.

There is a ranking cost. For `fintech`, hybrid lists the cap table before its owner.
Extended client top-1 falls from 15/15 to 14/15. In either mode, `utility bill` finds
the electricity bill and misses the water invoice. The case permits either document,
which explains why a passing suite can have imperfect recall. These are tuned
regression sets. Use fresh labels before adjusting the ranking again.

## Reproduce

Run from the repository root with Docker running. The output directories keep the
two modes and four suites separate.

```bash
for suite in golden heldout extended relevance; do
  for keyword in 0 1; do
    make eval EVAL_DATASET="evals/datasets/search_$suite.json" \
      EVAL_KEYWORD_ONLY="$keyword" EVAL_LABEL="review $suite" \
      EVAL_OUT_DIR="build/review/$suite/$keyword"
  done
done
```

The runner stops if a response reports degraded search. Targets with no eligible
queries are unavailable (a dash in the report and `null` in the JSON `met` field).
The [scoring guide](../models.md#how-the-numbers-were-scored) defines the metrics.
