# Search eval — 2026-12-12 — concept-map expansion (TASK-010), lexical only

Dataset `evals/datasets/search_golden.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.89 | ❌ |
| MRR | ≥ 0.70 | 0.91 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 0.86 | ❌ |

17 of 18 queries pass all their expectations.

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| brief-client | client | NevisWealth | ✅ | john_doe 1 | john_doe |
| brief-doc | document | address proof | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| client-email-fragment | client | tanaka-family-office | ✅ | akira_tanaka 1 | akira_tanaka |
| client-full-name | client | Jane Doe | ✅ | jane_doe 1 | jane_doe, john_doe |
| client-typo | client | Jon Doe | ✅ | john_doe 1 | john_doe, jane_doe |
| client-accent-insensitive | client | maria garcia | ✅ | maria_garcia 1 | maria_garcia |
| client-description | client | vineyard | ✅ | sofia_rossi 2 | sr_sale, sofia_rossi, sr_inheritance |
| client-last-name-shared | client | Doe | ✅ | john_doe 2, jane_doe 1 | jane_doe, john_doe, jd_passport, jd_utility |
| doc-proof-of-residence | document | proof of residence | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| doc-identity | document | identity document | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| doc-income | document | proof of income | ✅ | eb_payslip 3, mg_tax 2, jn_pension 1 | jn_pension, mg_tax, eb_payslip |
| doc-source-of-wealth | document | source of wealth | ✅ | sr_inheritance 1, sr_sale 2 | sr_inheritance, sr_sale, sofia_rossi, at_meeting |
| doc-estate | document | estate planning | ✅ | at_meeting 2, at_trust 1 | at_trust, at_meeting, akira_tanaka |
| doc-paraphrase-stock | document | employee shares vesting | ❌ | eb_rsu — | — |
| doc-risk | document | risk appetite | ✅ | lo_risk 2, jd_kyc 1 | jd_kyc, lo_risk |
| doc-exact-keyword | document | cap table | ✅ | nw_cap_table 1 | nw_cap_table |
| mixed-name-and-docs | any | Rossi | ✅ | sofia_rossi 1 | sofia_rossi, sr_inheritance |
| no-match | any | quantum chromodynamics | ✅ | — | — |

## Failing expectations

- `doc-paraphrase-stock` (`employee shares vesting`): expect_any_top3 [eb_rsu]

## Before / after (written by hand, TASK-010)

Saved as `2026-12-12-search-concept-map.*` so it does not overwrite the same-day baseline
[`2026-12-12-search.md`](2026-12-12-search.md) (`make eval` names reports by date). Change: concept-map
query expansion (decision D-035), concept map version `2026-12-12.1`; no other ranking change.

| Metric | Baseline (TASK-009) | Concept map (TASK-010) | Target |
|---|---|---|---|
| Document recall@5 | 0.17 | 0.89 | ≥ 0.90 |
| MRR | 0.56 | 0.91 | ≥ 0.70 |
| Client top-1 accuracy | 0.86 | 0.86 | ≥ 0.90 |
| Queries passing | 11 / 18 | 17 / 18 | — |

- Fixed: `brief-doc` (`address proof` → utility bill #1), `doc-proof-of-residence`, `doc-identity`,
  `doc-income`, `doc-source-of-wealth`, `doc-risk`; `doc-estate` now finds both documents
  (trust deed #1).
- Still failing: `doc-paraphrase-stock` (`employee shares vesting`) — a paraphrase with no
  shared words and no purpose phrase; that is the semantic channel's job (TASK-011). Its miss is
  the whole recall@5 gap (the other 8 document queries have every expected document in the top 5).
- Unchanged: client top-1 0.86 — `vineyard` ranks the vineyard sale document above Sofia Rossi
  (description-only match, 0.4); not a concept-map query, left for cross-type score tuning.
