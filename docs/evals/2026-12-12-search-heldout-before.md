# Search eval — 2026-12-12 — before: concept map 2026-12-12.1

Dataset `evals/datasets/search_heldout.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.25 | ❌ |
| MRR | ≥ 0.70 | 0.25 | ❌ |
| Client top-1 accuracy | ≥ 0.90 | n/a | ❌ |

5 of 17 queries pass all their expectations.

Counts include 16 ranked, 16 document, 0 client. No-match accuracy 1.00 (n=1).

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| h-id-docs | document | ID docs | ❌ | jd_passport —, nw_driving — | — |
| h-identification-owner | document | identification Noah | ❌ | nw_driving — | — |
| h-identity-filler | document | proof of identity documents | ❌ | jd_passport —, nw_driving — | — |
| h-identity-plural | document | identity documents | ❌ | jd_passport —, nw_driving — | — |
| h-address-evidence | document | address evidence | ❌ | jd_utility —, mg_water —, mg_bank —, lo_lease — | — |
| h-evidence-address-city | document | evidence of address Madrid | ❌ | mg_bank —, mg_water — | — |
| h-lease-city | document | lease Dublin | ✅ | lo_lease 1 | lo_lease |
| h-lease-copy | document | copy of the lease | ❌ | lo_lease — | — |
| h-lease-agreement | document | lease agreement | ✅ | lo_lease 1 | lo_lease |
| h-license-scan | document | driver license scan | ✅ | nw_driving 1 | nw_driving |
| h-pep-status | document | PEP status | ❌ | jd_kyc — | — |
| h-pep-long | document | politically exposed person | ✅ | jd_kyc 1 | jd_kyc |
| h-ipo-paperwork | document | IPO paperwork | ❌ | eb_rsu — | — |
| h-share-options | document | share options | ❌ | eb_rsu — | — |
| h-employee-options | document | employee stock options | ❌ | eb_rsu — | — |
| h-wealth-source-docs | document | wealth source documents | ❌ | sr_inheritance —, sr_sale — | sofia_rossi |
| h-neg-id-theft | any | ID theft insurance | ✅ | — | — |

## Failing expectations

- `h-id-docs` (`ID docs`): expect_any_top3 [jd_passport, nw_driving]
- `h-identification-owner` (`identification Noah`): expect_any_top3 [nw_driving]
- `h-identity-filler` (`proof of identity documents`): expect_any_top3 [jd_passport, nw_driving]
- `h-identity-plural` (`identity documents`): expect_any_top3 [jd_passport, nw_driving]
- `h-address-evidence` (`address evidence`): expect_any_top5 [jd_utility, mg_water, mg_bank, lo_lease]
- `h-evidence-address-city` (`evidence of address Madrid`): expect_any_top3 [mg_bank, mg_water]
- `h-lease-copy` (`copy of the lease`): expect_any_top3 [lo_lease]
- `h-pep-status` (`PEP status`): expect_any_top3 [jd_kyc]
- `h-ipo-paperwork` (`IPO paperwork`): expect_any_top3 [eb_rsu]
- `h-share-options` (`share options`): expect_any_top3 [eb_rsu]
- `h-employee-options` (`employee stock options`): expect_any_top3 [eb_rsu]
- `h-wealth-source-docs` (`wealth source documents`): expect_any_top5 [sr_inheritance, sr_sale]
