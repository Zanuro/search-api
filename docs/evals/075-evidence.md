# Search eval — 2026-12-14 — TASK-075 stronger evidence

Dataset `evals/datasets/search_evidence.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 1.00 | ✅ |
| MRR | ≥ 0.70 | 0.95 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | n/a | — |

13 of 13 queries pass all their expectations.

Counts include 10 ranked, 10 document, 0 client. No-match accuracy 1.00 (n=3).

Exhaustively labelled queries (n=10) · precision among returned top five 1.000, required recall@5 1.000. Optional matches count toward precision only. Empty returns score zero.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| shared | document | address proof | ✅ | bill 2, second 1, water 3 | second, bill, water |
| specific | document | electricity bill March 2024 | ✅ | bill 1, second 2 | bill, second |
| evidence | document | evidence of residency | ✅ | bill 1, second 3, water 2 | bill, water, second |
| verify | document | verification of residence 2025 | ✅ | water 1 | water |
| owner | document | Ines Lowe residence verification | ✅ | water 2 | ines, water |
| absent | document | proof of domicile 2023 | ✅ | — | — |
| permit | document | residence permit | ✅ | permit 1 | permit |
| tax | document | tax residence verification | ✅ | — | — |
| income | document | income verification | ✅ | stub 3, payroll 1, wages 2 | payroll, wages, stub |
| pay-period | document | proof of earnings 2024 | ✅ | payroll 2, wages 1 | wages, payroll |
| owner-income | document | Ines Lowe evidence of income 2025 | ✅ | stub 1 | stub, ines |
| absent-pay | document | proof of income 2021 | ✅ | — | — |
| software | document | payroll software | ✅ | policy 1 | policy |

## Failing expectations

None.
