# Search eval — 2026-12-13 — TASK-065 independent

Dataset `evals/datasets/search_independent.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 1.00 | ✅ |
| MRR | ≥ 0.70 | 0.97 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 1.00 | ✅ |

36 of 38 queries pass all their expectations.

Counts include 33 ranked, 21 document, 12 client. No-match accuracy 1.00 (n=5).

Exhaustively labelled queries (n=33) · precision among returned top five 0.970, required recall@5 1.000. Optional matches count toward precision only. Empty returns score zero.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| ind-01 | client | Ines Vega | ❌ | ines 1 | ines, tomas |
| ind-02 | client | Bell Cara | ✅ | cara 1 | cara |
| ind-03 | client | Ruth Fisher | ✅ | ruth 1 | ruth |
| ind-04 | client | t.vega@orchardrail.example.org | ❌ | tomas 1 | tomas, ines |
| ind-05 | client | cobaltquay | ✅ | ines 2, asha 1 | asha, ines |
| ind-06 | client | silvertram | ✅ | dan 1 | dan |
| ind-07 | client | ceramics studio | ✅ | ines 1 | ines |
| ind-08 | client | railway engineer | ✅ | tomas 1 | tomas |
| ind-09 | client | marine conservation | ✅ | cara 1 | cara |
| ind-10 | client | robotics founder | ✅ | leo 1 | leo |
| ind-11 | client | coastal flooding | ✅ | kim 1 | kim |
| ind-12 | client | jazz pianist | ✅ | dan 1 | dan |
| ind-13 | document | evidence of where I live | ✅ | d01 3, d04 1, d13 2 | d04, d13, d01 |
| ind-14 | document | residential address proof | ✅ | d01 3, d04 1, d13 2 | d04, d13, d01 |
| ind-15 | document | photo identification | ✅ | d02 3, d14 1, d20 2 | d14, d20, d02 |
| ind-16 | document | pay details for April | ✅ | d09 1, d15 2 | d09, d15 |
| ind-17 | document | personal tax returns | ✅ | d05 2, d19 1 | d19, d05 |
| ind-18 | document | payroll slips | ✅ | d09 2, d15 1 | d15, d09 |
| ind-19 | document | pension payments | ✅ | d03 1 | d03 |
| ind-20 | document | vesting schedule | ✅ | d07 1 | d07 |
| ind-21 | document | proceeds from selling shares | ✅ | d08 1 | d08 |
| ind-22 | document | probate papers | ✅ | d11 1 | d11 |
| ind-23 | document | train ticket | ✅ | d16 1 | d16 |
| ind-24 | document | low volatility | ✅ | d17 1 | d17 |
| ind-25 | document | 2025 tax filing | ✅ | d19 1 | d19 |
| ind-26 | document | water damage | ✅ | d12 1 | d12 |
| ind-27 | document | Ines proof of residence | ✅ | d01 1 | d01 |
| ind-28 | document | Vega identity document | ✅ | d02 1 | d02 |
| ind-29 | document | pay slip for Kim Sato | ✅ | d15 2 | kim, d15 |
| ind-30 | document | Asha Patel contract | ✅ | d10 2 | asha, d10 |
| ind-31 | document | Roux inheritance | ✅ | d11 1 | d11 |
| ind-32 | document | Bell 2024 tax return | ✅ | d05 1 | d05 |
| ind-33 | document | Vega pension payments | ✅ | d03 1 | d03 |
| ind-34 | any | volcanic ash permit | ✅ | — | — |
| ind-35 | any | submarine navigation log | ✅ | — | — |
| ind-36 | any | absent@northcanal.example.net | ✅ | — | — |
| ind-37 | any | helicopter pilot | ✅ | — | — |
| ind-38 | any | child custody order | ✅ | — | — |

## Failing expectations

- `ind-01` (`Ines Vega`): expect_exact_top5 [ines]
- `ind-04` (`t.vega@orchardrail.example.org`): expect_exact_top5 [tomas]
