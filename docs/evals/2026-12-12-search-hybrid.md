# Search eval — 2026-12-12 — Hybrid RRF k=60, cosine floor 0.67 (TASK-011)

Dataset `evals/datasets/search_golden.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 1.00 | ✅ |
| MRR | ≥ 0.70 | 0.97 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 1.00 | ✅ |

18 of 18 queries pass all their expectations.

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
| doc-income | document | proof of income | ✅ | eb_payslip 3, mg_tax 1, jn_pension 2 | mg_tax, jn_pension, eb_payslip |
| doc-source-of-wealth | document | source of wealth | ✅ | sr_inheritance 2, sr_sale 3 | sofia_rossi, sr_inheritance, sr_sale, at_meeting |
| doc-estate | document | estate planning | ✅ | at_meeting 1, at_trust 2 | at_meeting, at_trust, akira_tanaka |
| doc-paraphrase-stock | document | employee shares vesting | ✅ | eb_rsu 1 | eb_rsu |
| doc-risk | document | risk appetite | ✅ | lo_risk 2, jd_kyc 1 | jd_kyc, lo_risk |
| doc-exact-keyword | document | cap table | ✅ | nw_cap_table 1 | nw_cap_table |
| mixed-name-and-docs | any | Rossi | ✅ | sofia_rossi 1 | sofia_rossi, sr_inheritance |
| no-match | any | quantum chromodynamics | ✅ | — | — |

## Failing expectations

None.

## Comparison with [TASK-010](2026-12-12-search-concept-map.md)

| Metric | Concept map | Hybrid |
|---|---:|---:|
| Document recall@5 | 0.89 | 1.00 |
| MRR | 0.91 | 0.97 |
| Client top-1 | 0.86 | 1.00 |
| Queries passing | 17/18 | 18/18 |

The RSU letter now ranks first for the paraphrase. Sofia Rossi moves from second to first
for `vineyard`. For `source of wealth` the inheritance certificate moves from first to second.
See [D-036](../decision-log.md#d-036-hybrid-document-retrieval-and-cross-type-scores) for tuning.

After `make seed` and `make reindex`, the local Compose API answered **180 warm searches at
p95 7.7 ms** (target below 300 ms). One host-side HTTPX client issued all 18 queries once to
warm up, then ten more times sequentially. Wall time covered the HTTP request through receipt of
the full body, including embedding and SQL. All responses returned 200. The 171st sorted time
was 7.658 ms. This measures the demo workload without concurrent load or model startup.
