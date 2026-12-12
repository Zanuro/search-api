# Search eval — 2026-12-13 — TASK-061 golden (keyword only)

Dataset `evals/datasets/search_golden.json` (version 2), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.89 | ❌ |
| MRR | ≥ 0.70 | 0.88 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 1.00 | ✅ |

17 of 18 queries pass all their expectations.

Counts include 17 ranked, 9 document, 7 client. No-match accuracy 1.00 (n=1).

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| brief-client | client | NevisWealth | ✅ | john_doe 1 | john_doe |
| brief-doc | document | address proof | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| client-email-fragment | client | tanaka-family-office | ✅ | akira_tanaka 1 | akira_tanaka |
| client-full-name | client | Jane Doe | ✅ | jane_doe 1 | jane_doe, john_doe |
| client-typo | client | Jon Doe | ✅ | john_doe 1 | john_doe, jane_doe |
| client-accent-insensitive | client | maria garcia | ✅ | maria_garcia 1 | maria_garcia |
| client-description | client | vineyard | ✅ | sofia_rossi 1 | sofia_rossi, sr_sale, sr_inheritance |
| client-last-name-shared | client | Doe | ✅ | john_doe 2, jane_doe 1 | jane_doe, john_doe, jd_passport, jd_utility |
| doc-proof-of-residence | document | proof of residence | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| doc-identity | document | identity document | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| doc-income | document | proof of income | ✅ | eb_payslip 3, mg_tax 2, jn_pension 1 | jn_pension, mg_tax, eb_payslip |
| doc-source-of-wealth | document | source of wealth | ✅ | sr_inheritance 3, sr_sale 2 | sofia_rossi, sr_sale, sr_inheritance |
| doc-estate | document | estate planning | ✅ | at_meeting 3, at_trust 2 | akira_tanaka, at_trust, at_meeting |
| doc-paraphrase-stock | document | employee shares vesting | ❌ | eb_rsu — | — |
| doc-risk | document | risk appetite | ✅ | lo_risk 2, jd_kyc 1 | jd_kyc, lo_risk |
| doc-exact-keyword | document | cap table | ✅ | nw_cap_table 1 | nw_cap_table |
| mixed-name-and-docs | any | Rossi | ✅ | sofia_rossi 1, sr_inheritance 2 | sofia_rossi, sr_inheritance |
| no-match | any | quantum chromodynamics | ✅ | — | — |

## Failing expectations

- `doc-paraphrase-stock` (`employee shares vesting`): expect_any_top3 [eb_rsu]
