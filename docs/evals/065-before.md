# Search eval — 2026-12-13 — TASK-065 followup before 9a2c401

Dataset `evals/datasets/search_followup.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.76 | ❌ |
| MRR | ≥ 0.70 | 0.75 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 1.00 | ✅ |

9 of 24 queries pass all their expectations.

Counts include 19 ranked, 17 document, 2 client. No-match accuracy 0.40 (n=5).

Exhaustively labelled queries (n=19) · precision among returned top five 0.702, required recall@5 0.789. Optional matches count toward precision only. Empty returns score zero.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| check-01 | document | tax filings 2023 | ❌ | p02 2, p03 1 | p03, p02, p01, p07, p18 |
| check-02 | document | Elena Finch tax return 2022 | ❌ | p01 1 | p01, finch, p02 |
| check-03 | any | income tax return 2020 | ❌ | — | p03, p01, p02, p07 |
| check-04 | document | 2023 tax return for Ivo Petrov | ✅ | p03 1 | p03, petrov |
| check-05 | any | 2022 and 2023 tax returns | ❌ | — | p03, p02, p01, p07 |
| check-06 | document | proof of home address | ❌ | p04 —, p10 —, p16 1 | p16 |
| check-07 | document | proof of residence for Jane Kirk | ❌ | p04 3 | kirk, p05, p04 |
| check-08 | document | Maya Nolan address evidence | ✅ | p10 2 | nolan, p10 |
| check-09 | document | electricity bill 2025 | ✅ | p04 1 | p04 |
| check-10 | document | remuneration slips | ❌ | p06 1, p07 2, p08 — | p06, p07 |
| check-11 | document | November 2024 pay slips | ❌ | p07 3, p08 1 | p08, p06, p07, p18, p09 |
| check-12 | document | Remy Vidal payroll slip 2023 | ❌ | p06 2 | vidal, p06, p07 |
| check-13 | any | salary slips for 2021 | ❌ | — | p06, p07, p08, p03 |
| check-14 | document | proof of salary for Theo Snow | ❌ | p08 — | snow |
| check-15 | document | payroll software training | ✅ | p15 1 | p15 |
| check-16 | document | documents proving inheritance | ❌ | p12 — | — |
| check-17 | document | photo identification documents | ❌ | p11 —, p17 — | — |
| check-18 | document | share disposal proceeds | ✅ | p14 1 | p14 |
| check-19 | document | employee stock award | ✅ | p13 1 | p13 |
| check-20 | document | pension statement 2024 | ❌ | p18 1 | p18, p07, p16 |
| check-21 | client | finch@harborlight.example.org | ❌ | finch 1 | finch, lin, snow, kirk, nolan |
| check-22 | client | Zoe Lin | ✅ | lin 1 | lin |
| check-23 | any | hurricane insurance renewal | ✅ | — | — |
| check-24 | any | university admission letter | ✅ | — | — |

## Failing expectations

- `check-01` (`tax filings 2023`): expect_exact_top5 [p02, p03]
- `check-02` (`Elena Finch tax return 2022`): expect_exact_top5 [p01]
- `check-03` (`income tax return 2020`): expect_empty []
- `check-05` (`2022 and 2023 tax returns`): expect_empty []
- `check-06` (`proof of home address`): expect_exact_top5 [p04, p10, p16]
- `check-07` (`proof of residence for Jane Kirk`): expect_exact_top5 [p04]
- `check-10` (`remuneration slips`): expect_exact_top5 [p06, p07, p08]
- `check-11` (`November 2024 pay slips`): expect_exact_top5 [p07, p08]
- `check-12` (`Remy Vidal payroll slip 2023`): expect_exact_top5 [p06]
- `check-13` (`salary slips for 2021`): expect_empty []
- `check-14` (`proof of salary for Theo Snow`): expect_exact_top5 [p08]
- `check-16` (`documents proving inheritance`): expect_exact_top5 [p12]
- `check-17` (`photo identification documents`): expect_exact_top5 [p11, p17]
- `check-20` (`pension statement 2024`): expect_exact_top5 [p18]
- `check-21` (`finch@harborlight.example.org`): expect_exact_top5 [finch]
