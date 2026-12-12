# Search eval — 2026-12-12 — Documents below identifier matches (after TASK-041)

Dataset `evals/datasets/search_golden.json` (version 2), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 1.00 | ✅ |
| MRR | ≥ 0.70 | 0.97 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 1.00 | ✅ |

18 of 18 queries pass all their expectations.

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
| doc-income | document | proof of income | ✅ | eb_payslip 3, mg_tax 1, jn_pension 2 | mg_tax, jn_pension, eb_payslip |
| doc-source-of-wealth | document | source of wealth | ✅ | sr_inheritance 2, sr_sale 3 | sofia_rossi, sr_inheritance, sr_sale, at_meeting |
| doc-estate | document | estate planning | ✅ | at_meeting 1, at_trust 2 | at_meeting, at_trust, akira_tanaka |
| doc-paraphrase-stock | document | employee shares vesting | ✅ | eb_rsu 1 | eb_rsu |
| doc-risk | document | risk appetite | ✅ | lo_risk 2, jd_kyc 1 | jd_kyc, lo_risk |
| doc-exact-keyword | document | cap table | ✅ | nw_cap_table 1 | nw_cap_table |
| mixed-name-and-docs | any | Rossi | ✅ | sofia_rossi 1, sr_inheritance 2 | sofia_rossi, sr_inheritance |
| no-match | any | quantum chromodynamics | ✅ | — | — |

## Failing expectations

None.

## Before and after (TASK-041, D-064)

When both channels agree on a document, the best document now scores 0.7 (the top of the
client typo band) instead of 1.0, so a client whose name or email matches (`0.8`, `1.0`)
always lists above documents. Without agreement the ceiling stays 0.4.

`make eval` ran on `main` (label "before TASK-041") and on this branch, each on a fresh
throwaway Postgres with the real embedding model, for the golden set and the held-out set
(`EVAL_DATASET=evals/datasets/search_heldout.json`). Apart from the label line, the before and
after reports are byte-identical for both datasets: same metrics, ranks and top results.
[Golden ranks](2026-12-12-search-document-ceiling.json) ·
[held-out report](2026-12-12-search-heldout-document-ceiling.md).

| Metric | Golden before | Golden after | Held-out before | Held-out after |
|---|---:|---:|---:|---:|
| Document recall@5 | 1.00 | 1.00 | 0.88 | 0.88 |
| MRR | 0.97 | 0.97 | 0.84 | 0.84 |
| Client top-1 accuracy | 1.00 | 1.00 | n/a | n/a |
| Queries passing | 18/18 | 18/18 | 15/17 | 15/17 |

Neither set has a document that both channels agree on and that also matches a client's name
or email, so neither can show the gain. The new tests add one: a memo titled "NevisWealth
onboarding memo" for John Doe, given keyword and semantic agreement (scripted candidates in
`tests/unit/test_search_api.py`, a stored passage vector in `tests/db/test_search_api.py`).
Before the change the memo listed first (1.0 above 0.8); now John Doe lists first.
