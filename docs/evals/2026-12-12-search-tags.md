# Search eval — 2026-12-12 — Hybrid with Groq tags (TASK-015)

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
| brief-doc | document | address proof | ✅ | jd_utility 1, mg_water 2, mg_bank 4, lo_lease 5 | jd_utility, mg_water, jn_pension, mg_bank, lo_lease |
| client-email-fragment | client | tanaka-family-office | ✅ | akira_tanaka 1 | akira_tanaka |
| client-full-name | client | Jane Doe | ✅ | jane_doe 1 | jane_doe, john_doe |
| client-typo | client | Jon Doe | ✅ | john_doe 1 | john_doe, jane_doe |
| client-accent-insensitive | client | maria garcia | ✅ | maria_garcia 1 | maria_garcia |
| client-description | client | vineyard | ✅ | sofia_rossi 1 | sofia_rossi, sr_sale, sr_inheritance |
| client-last-name-shared | client | Doe | ✅ | john_doe 2, jane_doe 1 | jane_doe, john_doe, jd_passport, jd_utility |
| doc-proof-of-residence | document | proof of residence | ✅ | jd_utility 2, mg_water 5, mg_bank 4, lo_lease 1 | lo_lease, jd_utility, nw_driving, mg_bank, mg_water |
| doc-identity | document | identity document | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| doc-income | document | proof of income | ✅ | eb_payslip 2, mg_tax 1, jn_pension 3 | mg_tax, eb_payslip, jn_pension, mg_bank |
| doc-source-of-wealth | document | source of wealth | ✅ | sr_inheritance 2, sr_sale 3 | sofia_rossi, sr_inheritance, sr_sale, at_meeting |
| doc-estate | document | estate planning | ✅ | at_meeting 1, at_trust 2 | at_meeting, at_trust, akira_tanaka |
| doc-paraphrase-stock | document | employee shares vesting | ✅ | eb_rsu 1 | eb_rsu |
| doc-risk | document | risk appetite | ✅ | lo_risk 2, jd_kyc 1 | jd_kyc, lo_risk |
| doc-exact-keyword | document | cap table | ✅ | nw_cap_table 1 | nw_cap_table |
| mixed-name-and-docs | any | Rossi | ✅ | sofia_rossi 1 | sofia_rossi, sr_inheritance |
| no-match | any | quantum chromodynamics | ✅ | — | — |

## Failing expectations

None.

## TASK-015 comparison and decision

Keep the optional tags under PRD 003's no-regression rule. Aggregate quality was unchanged.
The [unkeyed report](2026-12-12-search-no-tags.md) matches the pre-migration run on every query.
The two JSON reports preserve the scores and ranked fixture keys
[without tags](2026-12-12-search-no-tags.json) and [with tags](2026-12-12-search-tags.json).

| Observation | Without tags | With Groq tags |
|---|---:|---:|
| Documents with nonempty tags and source `llm` | 0/18 | 18/18 |
| Document recall@5 | 1.00 | 1.00 |
| MRR | 0.970588 | 0.970588 |
| Client top-1 accuracy | 1.00 | 1.00 |
| Passing queries | 18/18 | 18/18 |

The utility bill received `utility bill` and `proof of address`. Both assignment examples
still ranked first. Three queries changed order or gained a result in the top five.

- For `address proof`, the water invoice moved from fourth to second. A pension statement
  mentioning a home address appeared third.
- For `proof of residence`, the lease moved from third to first. A driving licence appeared third.
- For `proof of income`, the payslip moved from third to second. A bank statement appeared fourth.

Those extra results are outside the labeled relevant sets. The metrics can stay flat
while precision changes. This small dataset shows no aggregate improvement and cannot
establish whether advisors would accept the additional documents.

Run `make eval EVAL_LABEL="Hybrid without tags (TASK-015)"`, then with a configured Groq key
run `make eval EVAL_WITH_TAGS=1 EVAL_LABEL="Hybrid with Groq tags (TASK-015)"`. Each uses a fresh
Postgres 17 database and real local bge-small embeddings. Only the second sends the fictional
document bodies to `openai/gpt-oss-20b`. Model outputs may vary. Coverage is checked before
scoring. A preliminary run with five rate-limited uploads was rejected at 13/18. The final
run spaced requests six seconds apart and used no fallbacks.
