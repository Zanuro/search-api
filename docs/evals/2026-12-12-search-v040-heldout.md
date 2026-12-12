# Search eval — 2026-12-12 — v0.4.0 heldout (TASK-050)

Dataset `evals/datasets/search_heldout.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.88 | ❌ |
| MRR | ≥ 0.70 | 0.84 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | n/a | ❌ |

15 of 17 queries pass all their expectations.

Counts include 16 ranked, 16 document, 0 client. No-match accuracy 1.00 (n=1).

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| h-id-docs | document | ID docs | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| h-identification-owner | document | identification Noah | ✅ | nw_driving 1 | nw_driving |
| h-identity-filler | document | proof of identity documents | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| h-identity-plural | document | identity documents | ❌ | jd_passport —, nw_driving — | — |
| h-address-evidence | document | address evidence | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| h-evidence-address-city | document | evidence of address Madrid | ✅ | mg_bank 1, mg_water 2 | mg_bank, mg_water |
| h-lease-city | document | lease Dublin | ✅ | lo_lease 1 | lo_lease |
| h-lease-copy | document | copy of the lease | ✅ | lo_lease 1 | lo_lease |
| h-lease-agreement | document | lease agreement | ✅ | lo_lease 1 | lo_lease |
| h-license-scan | document | driver license scan | ✅ | nw_driving 1 | nw_driving |
| h-pep-status | document | PEP status | ✅ | jd_kyc 1 | jd_kyc |
| h-pep-long | document | politically exposed person | ✅ | jd_kyc 1 | jd_kyc |
| h-ipo-paperwork | document | IPO paperwork | ✅ | eb_rsu 1 | eb_rsu |
| h-share-options | document | share options | ✅ | eb_rsu 1 | eb_rsu |
| h-employee-options | document | employee stock options | ❌ | eb_rsu — | — |
| h-wealth-source-docs | document | wealth source documents | ✅ | sr_inheritance 2, sr_sale 3 | sofia_rossi, sr_inheritance, sr_sale, at_meeting |
| h-neg-id-theft | any | ID theft insurance | ✅ | — | — |

## Failing expectations

- `h-identity-plural` (`identity documents`): expect_any_top3 [jd_passport, nw_driving]
- `h-employee-options` (`employee stock options`): expect_any_top3 [eb_rsu]

Apart from the label, this run on v0.4.0 matches
[search-heldout-document-ceiling](2026-12-12-search-heldout-document-ceiling.md) (TASK-041) line for
line. The two failures stay unfixed: fixing them here would tune on held-out queries. They are
follow-ups F4 and F5 in the [extended report](2026-12-12-search-v040-extended.md#failures-and-candidate-follow-ups).
