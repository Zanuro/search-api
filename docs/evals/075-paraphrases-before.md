# Search eval — 2026-12-14 — TASK-075 before paraphrases

Dataset `evals/datasets/search_paraphrases.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.58 | ❌ |
| MRR | ≥ 0.70 | 0.58 | ❌ |
| Client top-1 accuracy | ≥ 0.90 | n/a | — |

7 of 12 queries pass all their expectations.

Counts include 12 ranked, 12 document, 0 client. No-match accuracy n/a (n=0).

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| address-1 | document | address proof | ✅ | utility 3, short-bill 2, electricity 1 | electricity, short-bill, utility |
| address-2 | document | proof of residence | ✅ | utility 3, short-bill 2, electricity 1 | electricity, short-bill, utility |
| address-3 | document | proof of residency | ✅ | utility 3, short-bill 2, electricity 1 | electricity, short-bill, utility |
| address-4 | document | proof of where I live | ✅ | utility 3, short-bill 2, electricity 1 | electricity, short-bill, utility |
| address-5 | document | proof of domicile | ❌ | utility —, short-bill —, electricity — | — |
| address-6 | document | evidence of residence | ❌ | utility —, short-bill —, electricity — | — |
| address-7 | document | verification of residency | ❌ | utility —, short-bill —, electricity — | — |
| address-8 | document | residence verification | ❌ | utility —, short-bill —, electricity — | — |
| income-1 | document | pay stub | ✅ | pay-stub 1 | pay-stub |
| income-2 | document | proof of income | ❌ | pay-stub — | — |
| identity-1 | document | identity proof | ✅ | passport 1 | passport |
| identity-2 | document | photo identification | ✅ | passport 1 | passport |

## Failing expectations

- `address-5` (`proof of domicile`): expect_any_top5 [utility, short-bill, electricity]
- `address-6` (`evidence of residence`): expect_any_top5 [utility, short-bill, electricity]
- `address-7` (`verification of residency`): expect_any_top5 [utility, short-bill, electricity]
- `address-8` (`residence verification`): expect_any_top5 [utility, short-bill, electricity]
- `income-2` (`proof of income`): expect_any_top5 [pay-stub]
