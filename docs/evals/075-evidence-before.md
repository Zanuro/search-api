# Search eval — 2026-12-14 — TASK-075 before evidence

Dataset `evals/datasets/search_evidence.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.40 | ❌ |
| MRR | ≥ 0.70 | 0.40 | ❌ |
| Client top-1 accuracy | ≥ 0.90 | n/a | — |

4 of 13 queries pass all their expectations.

Counts include 10 ranked, 10 document, 0 client. No-match accuracy 0.67 (n=3).

Exhaustively labelled queries (n=10) · precision among returned top five 0.475, required recall@5 0.400. Optional matches count toward precision only. Empty returns score zero.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| shared | document | address proof | ❌ | bill 2, second 1, water 4 | second, bill, policy, water |
| specific | document | electricity bill March 2024 | ❌ | bill 1, second 2 | bill, second, permit, wages |
| evidence | document | evidence of residency | ❌ | bill —, second —, water — | permit |
| verify | document | verification of residence 2025 | ❌ | water — | policy |
| owner | document | Ines Lowe residence verification | ❌ | water — | ines, permit |
| absent | document | proof of domicile 2023 | ✅ | — | — |
| permit | document | residence permit | ✅ | permit 1 | permit |
| tax | document | tax residence verification | ❌ | — | permit |
| income | document | income verification | ❌ | stub —, payroll —, wages — | — |
| pay-period | document | proof of earnings 2024 | ❌ | payroll —, wages — | — |
| owner-income | document | Ines Lowe evidence of income 2025 | ❌ | stub — | ines |
| absent-pay | document | proof of income 2021 | ✅ | — | — |
| software | document | payroll software | ✅ | policy 1 | policy |

## Failing expectations

- `shared` (`address proof`): expect_exact_top5 [bill, second, water]
- `specific` (`electricity bill March 2024`): expect_exact_top5 [bill, second]
- `evidence` (`evidence of residency`): expect_exact_top5 [bill, second, water]
- `verify` (`verification of residence 2025`): expect_exact_top5 [water]
- `owner` (`Ines Lowe residence verification`): expect_exact_top5 [water]
- `tax` (`tax residence verification`): expect_empty []
- `income` (`income verification`): expect_exact_top5 [stub, payroll, wages]
- `pay-period` (`proof of earnings 2024`): expect_exact_top5 [payroll, wages]
- `owner-income` (`Ines Lowe evidence of income 2025`): expect_exact_top5 [stub]
