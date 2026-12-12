# Search eval — 2026-12-12 — after: concept map 2026-12-12.2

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

## Before and after: concept-map gaps (TASK-046, D-072)

Concept map `2026-12-12.1` → `2026-12-12.2`. It adds the purposes `ID`/`identification`, `evidence of
address`/`address evidence`, `lease` (tenancy), US spellings of `driving licence`, `PEP`, `IPO`/`stock
options`/`share options` (equity compensation) and `wealth source`. It also adds the filler words
(`docs`, `documents`, `copy`, `scan`, `paperwork`, …) that no longer count as required context, and
a guard: words that already name evidence (`id card`, `lease agreement`) never start a purpose.

The held-out set ([`evals/datasets/search_heldout.json`](../../evals/datasets/search_heldout.json),
17 fictional queries over the golden seed) was written and committed **before** the map changed.
It was not used to tune the map. Its "before" run is the first measurement after the commit. The
adversarial set is the search lab's 40 queries (gitignored lab file, 14 clients). The map was
tuned on it, so it shows fit, not generalisation.

| Dataset | Queries pass | Document recall@5 | MRR | Client top-1 | No-match accuracy |
|---|---|---|---|---|---|
| Golden, before | 18/18 | 1.00 | 0.97 | 1.00 | 1.00 (n=1) |
| Golden, after | 18/18 | 1.00 | 0.97 | 1.00 | 1.00 (n=1) |
| Held-out, before | 5/17 | 0.25 | 0.25 | n/a | 1.00 (n=1) |
| Held-out, after | 15/17 | 0.88 | 0.84 | n/a | 1.00 (n=1) |
| Adversarial (lab, tuned on), before | 25/40 | 0.55 | 0.64 | 0.77 | 0.50 (n=4) |
| Adversarial (lab, tuned on), after | 33/40 | 0.91 | 0.83 | 0.77 | 0.50 (n=4) |

Golden per-query ranks are identical before and after.

Per-query held-out reports: [before](2026-12-12-search-heldout-before.md),
[after](2026-12-12-search-heldout-after.md). Ten queries newly pass. No query that passed before
fails now. `ID theft insurance` still returns nothing: its other words stay required, and no
document holds them.

Two held-out queries still fail. They were left as they are, because fixing them now would tune
the map on the held-out set:

- `identity documents`: the trigger is `identity document`, and purposes match whole words, so
  the plural misses. The filler list does not help, because `documents` is part of the purpose
  phrase here. A fix would need plural-tolerant triggers, which is a separate change.
- `employee stock options`: `stock options` expands, but `employee` stays required context
  (D-035), and the RSU grant letter does not contain it. Because the query has context, the
  semantic channel is limited to lexical candidates too. It failed before as well, so this is not
  a regression.

The adversarial failures left after the change are client typos (`Jhon Doe`, `Garsia`, `Brwn`), an
owner name the documents do not hold (`Maria proof of address`), a question
(`where did the money come from`) and two negatives (`of`, `' OR 1=1 --`). None of them is a
concept-map gap.

Reproduce: `make eval EVAL_DATASET=evals/datasets/search_heldout.json` (and the default for the
golden set).
