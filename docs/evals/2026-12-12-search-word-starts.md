# Search eval — 2026-12-12 — Client substrings at word starts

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

## Before and after (TASK-038, D-061)

A client substring match now needs each query term to start a word of the first name, last name
or email, and the email's top-level domain no longer counts as a word to start
(`com` alone matches no `.com` address; `neviswealth.com` still does).

`make eval` ran on `main` (label "Before TASK-038") and on this branch, each on a fresh
throwaway Postgres with the real embedding model. The two reports have the same metrics,
ranks and top results for all 18 queries. The comparison omits only the label and date.
[Recorded ranks](2026-12-12-search-word-starts.json).

| Metric | Before | After |
|---|---:|---:|
| Document recall@5 | 1.00 | 1.00 |
| MRR | 0.97 | 0.97 |
| Client top-1 accuracy | 1.00 | 1.00 |
| Queries passing | 18/18 | 18/18 |

The golden set has no query that matches inside a word, so it cannot show the gain. A disposable
compose stack held the seed data, four clients named Ann, Annabel, Joanna and Hannah, and 20,000
synthetic clients (15 first names, 12 last names, six email domains, seven top-level domains)
after `VACUUM ANALYZE`. The table counts rows that pass the substring rule (old:
`search_identity LIKE ALL`; new: the LIKE anchor plus the word-start regexes). It also gives
the median `EXPLAIN ANALYZE` execution time of the whole candidate query over five runs, for
both versions of `search/postgres.py`.

| q | Substring rows before | After | Query ms before | After |
|---|---:|---:|---:|---:|
| `a` | 20,012 (every client) | 2,671 | 226.0 | 73.6 |
| `an` | 12,228 | 2,669 | 162.1 | 74.3 |
| `ann` | 4,005 | 1,335 | 45.2 | 20.9 |
| `oe` | 4,001 | 0 | 81.6 | 40.2 |
| `com` | 2,863 | 0 | 43.7 | 16.8 |
| `it` | 5,715 | 0 | 96.3 | 41.5 |
| `neviswealth` | 1 | 1 | 8.0 | 8.3 |
| `wealth` | 3,335 | 3,334 | 41.9 | 58.5 |
| `john doe` | 1 | 1 | 0.3 | 0.3 |

- `ann` now finds Ann (exact, 1.0) and Annabel (0.8). Joanna and Hannah dropped out because
  `ann` sits inside their names and starts none of their words. The 1,335 rows are the synthetic
  Anns plus those two.
- `wealth` keeps 3,334 rows because `wealthgroup` is a domain word that starts with it. Only
  John Doe's `neviswealth` (inside a word) dropped out. Every kept row runs the regex, so this
  query got slower: 41.9 → 58.5 ms.
- Index use: for terms of three or more characters, `search_identity LIKE '%ann%'` is still the
  Bitmap Index Scan on `clients_search_identity_trgm_idx` inside the BitmapOr, and the regexes
  are a recheck filter on its rows. For `neviswealth` the whole query took about 8 ms. One- and
  two-character terms have no trigram, so `a` and `an` used a sequential scan before and after.
  They now return fewer rows, which is why they got faster.
- These timings come from a warm local Docker Postgres and vary by about ±20% from run to run.
  They show a direction, not a hosted latency guarantee.
