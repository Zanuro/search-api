# Search eval — 2026-12-12 — TASK-052 relevance

Dataset `evals/datasets/search_relevance.json` (version 2), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | n/a | ❌ |
| MRR | ≥ 0.70 | 0.40 | ❌ |
| Client top-1 accuracy | ≥ 0.90 | n/a | ❌ |

10 of 20 queries pass all their expectations.

Counts include 16 ranked, 0 document, 0 client. No-match accuracy 1.00 (n=4).

Exhaustively labelled queries (n=16) · precision among returned top five 0.479, required recall@5 0.438. Optional matches count toward precision only. Empty returns score zero.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| r-01 | any | García bank statement | ✅ | mg_bank 1 | mg_bank |
| r-02 | any | pension statement for Jane Doe | ✅ | jn_pension 1 | jn_pension |
| r-03 | any | Emma Brown salary slip | ❌ | eb_payslip — | emma_brown |
| r-04 | any | John risk tolerance | ❌ | jd_kyc — | — |
| r-05 | any | Liam O'Connor rental contract | ✅ | lo_lease 1 | lo_lease, liam_oconnor |
| r-06 | any | Sofia Rossi sale agreement | ❌ | sr_sale 3 | sofia_rossi, sr_inheritance, sr_sale |
| r-07 | any | evidence of employment | ❌ | eb_payslip — | — |
| r-08 | any | employment verification | ❌ | eb_payslip — | — |
| r-09 | any | wealth evidence | ❌ | sr_sale —, sr_inheritance — | — |
| r-10 | any | real estate documents | ❌ | sr_sale —, lo_lease — | — |
| r-11 | any | property paperwork | ❌ | sr_sale —, lo_lease — | — |
| r-12 | any | Madrid business owner | ❌ | maria_garcia — | — |
| r-13 | any | owner of bakeries | ❌ | maria_garcia — | — |
| r-14 | any | vineyard inheritance | ✅ | sofia_rossi 2, sr_inheritance 1 | sr_inheritance, sofia_rossi, sr_sale |
| r-15 | any | portfolio review | ✅ | jn_dividends 1 | jn_dividends |
| r-16 | any | driving licence | ✅ | nw_driving 1 | nw_driving |
| r-17 | any | quantum property documents | ✅ | — | — |
| r-18 | any | employment contract for astronauts | ✅ | — | — |
| r-19 | any | bicycle shop owner | ✅ | — | — |
| r-20 | any | Nadia Zhou proof of residency | ✅ | — | — |

## Failing expectations

- `r-03` (`Emma Brown salary slip`): expect_exact_top5 [eb_payslip]
- `r-04` (`John risk tolerance`): expect_exact_top5 [jd_kyc]
- `r-06` (`Sofia Rossi sale agreement`): expect_exact_top5 [sr_sale]
- `r-07` (`evidence of employment`): expect_exact_top5 [eb_payslip]
- `r-08` (`employment verification`): expect_exact_top5 [eb_payslip]
- `r-09` (`wealth evidence`): expect_exact_top5 [sr_sale, sr_inheritance]
- `r-10` (`real estate documents`): expect_exact_top5 [sr_sale, lo_lease]
- `r-11` (`property paperwork`): expect_exact_top5 [sr_sale, lo_lease]
- `r-12` (`Madrid business owner`): expect_exact_top5 [maria_garcia]
- `r-13` (`owner of bakeries`): expect_exact_top5 [maria_garcia]
