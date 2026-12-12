# Search eval — 2026-12-12 — Pagination and expanded retrieval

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

## Scale check

[Baseline](2026-12-12-search-no-tags.md) and this run agree on all three
quality metrics and 18/18 queries. [Recorded ranks](2026-12-12-search-pages.json)
used the real embedding model on the seed corpus.

Separately, a disposable Docker stack used the same Postgres volume before and
after the change. To the eight clients and 18 documents, add 3,000 Pat Scaling
clients and 5,000 Ledger records of about 1 KB, each with a single random vector.
Give each group one timestamp. Assign 1,000 documents to one client. Warm all
four HTTP routes, then issue one request per route concurrently for 25 rounds.
Nearest-rank p95 includes local HTTP. Random vectors test load only.

| Request | Rows before → after | Bytes before → after | p95 ms before → after |
|---|---:|---:|---:|
| Owner documents, limit 20 | 1000 → 20 | 1349894 → 27000 | 29.8 → 5.6 |
| Scaling, client, limit 100 | 50 → 100 | 14837 → 29676 | 35.8 → 43.0 |
| Ledger, document, limit 20 | 20 → 20 | 19153 → 19153 | 33.6 → 32.4 |
| address proof, mixed | 4 → 4 | 3725 → 3725 | 36.9 → 30.5 |

Traversed 50 inventory pages and 30 client pages in exact descending UUID
order with all expected IDs once. Seven pages at limit 19 returned 120 distinct
Ledger hits within the lexical pool. EXPLAIN ANALYZE used the owner index.
The seed retry created zero records. These small warm samples give no hosted
capacity guarantee. Increasing client results doubled the payload. Common queries
still pay for matching and ranking, and each hybrid page repeats inference.
