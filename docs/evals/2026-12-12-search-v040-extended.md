# Search eval — 2026-12-12 — v0.4.0 extended (TASK-050)

Dataset `evals/datasets/search_extended.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.66 | ❌ |
| MRR | ≥ 0.70 | 0.79 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 0.87 | ❌ |

33 of 40 queries pass all their expectations.

Counts include 35 ranked, 19 document, 15 client. No-match accuracy 1.00 (n=5).

## Queries

| Query | Kind | q | Pass | Rank of expected | Top results |
|---|---|---|---|---|---|
| x-client-first-name | client | Akira | ✅ | akira_tanaka 1 | akira_tanaka, at_trust |
| x-client-partial-first | client | Emm | ✅ | emma_brown 1 | emma_brown |
| x-client-typo-last | client | Rosi | ✅ | sofia_rossi 1 | sofia_rossi |
| x-client-typo-first | client | Sophia Rossi | ✅ | sofia_rossi 1 | sofia_rossi |
| x-client-typo-full | client | Maria Garsia | ✅ | maria_garcia 1 | maria_garcia |
| x-client-apostrophe | client | OConnor | ✅ | liam_oconnor 1 | liam_oconnor |
| x-client-email-local | client | a.tanaka | ✅ | akira_tanaka 1 | akira_tanaka |
| x-client-email-full | client | emma.brown@gmail.com | ✅ | emma_brown 1 | emma_brown |
| x-client-domain-company | client | rossiwines | ✅ | sofia_rossi 1 | sofia_rossi |
| x-client-domain-full | client | wealthy-ventures.com | ✅ | noah_wealth 1 | noah_wealth |
| x-client-topic-fintech | client | fintech | ✅ | noah_wealth 2 | nw_cap_table, noah_wealth |
| x-client-topic-bakery | client | bakery owner | ❌ | maria_garcia — | — |
| x-client-topic-teacher | client | retired teacher | ✅ | jane_doe 1 | jane_doe |
| x-client-topic-architect | client | architect | ✅ | liam_oconnor 1 | liam_oconnor |
| x-client-topic-angel | client | angel investor | ✅ | noah_wealth 1 | noah_wealth, nw_cap_table |
| x-doc-utility | document | utility bill | ✅ | jd_utility 1, mg_water — | jd_utility |
| x-doc-address | document | proof of address | ✅ | jd_utility 1, mg_water 4, mg_bank 2, lo_lease 3 | jd_utility, mg_bank, lo_lease, mg_water |
| x-doc-photo-id | document | photo ID | ✅ | jd_passport 2, nw_driving 1 | nw_driving, jd_passport |
| x-doc-passport | document | passport copy | ✅ | jd_passport 1 | jd_passport |
| x-doc-salary | document | salary evidence | ✅ | eb_payslip 1 | eb_payslip |
| x-doc-pay-slip | document | pay slip | ✅ | eb_payslip 1 | eb_payslip |
| x-doc-origin-funds | document | origin of funds | ✅ | sr_inheritance 1, sr_sale 2 | sr_inheritance, sr_sale, at_meeting |
| x-doc-proof-wealth | document | proof of wealth | ❌ | sr_inheritance —, sr_sale — | — |
| x-doc-tax-return | document | tax return | ✅ | mg_tax 1 | mg_tax |
| x-doc-tax-documents | document | tax documents | ✅ | mg_tax 1 | mg_tax |
| x-doc-employment | document | proof of employment | ❌ | eb_payslip — | — |
| x-doc-property | document | property documents | ❌ | lo_lease —, sr_sale — | — |
| x-doc-rental | document | rental contract | ✅ | lo_lease 1 | lo_lease |
| x-doc-title-trust | document | Trust deed draft | ✅ | at_trust 1 | at_trust, at_meeting |
| x-doc-title-inheritance | document | Certificate of inheritance | ✅ | sr_inheritance 1 | sr_inheritance |
| x-mixed-doe-passport | document | John Doe passport | ✅ | jd_passport 1 | jd_passport, john_doe |
| x-mixed-garcia-address | document | Maria Garcia proof of address | ❌ | mg_bank —, mg_water — | maria_garcia |
| x-mixed-brown-tax | document | Emma Brown tax | ❌ | eb_rsu —, eb_payslip — | emma_brown |
| x-mixed-tanaka-trust | any | Tanaka trust | ✅ | akira_tanaka 2, at_trust 1 | at_trust, akira_tanaka |
| x-mixed-jane-pension | document | Jane pension | ❌ | jn_pension — | — |
| x-neg-crypto | any | cryptocurrency wallet | ✅ | — | — |
| x-neg-unknown-person | any | Olivia Schmidt | ✅ | — | — |
| x-neg-marriage | any | marriage certificate | ✅ | — | — |
| x-neg-car-insurance | any | car insurance policy | ✅ | — | — |
| x-neg-domain | any | yahoo.com | ✅ | — | — |

## Failing expectations

- `x-client-topic-bakery` (`bakery owner`): expect_any_top3 [maria_garcia]
- `x-doc-proof-wealth` (`proof of wealth`): expect_any_top5 [sr_inheritance, sr_sale]
- `x-doc-employment` (`proof of employment`): expect_any_top3 [eb_payslip]
- `x-doc-property` (`property documents`): expect_any_top5 [lo_lease, sr_sale]
- `x-mixed-garcia-address` (`Maria Garcia proof of address`): expect_any_top3 [mg_bank, mg_water]
- `x-mixed-brown-tax` (`Emma Brown tax`): expect_any_top3 [eb_rsu, eb_payslip]
- `x-mixed-jane-pension` (`Jane pension`): expect_any_top3 [jn_pension]

## Failures and candidate follow-ups

The 40 queries were committed (`3536f79`) before this run and were not used to change any ranking
or matching code. TASK-050 changed none. The seven failures fall into three causes; the
[Opus judge](2026-12-12-judge-opus.md) agreed with all seven.

| # | Cause | Queries | Candidate follow-up |
|---|---|---|---|
| F1 | A client description match needs every query word after English stemming (`plainto_tsquery` is an AND). `owner` does not stem to `owns`. | `bakery owner` | Score description matches by the share of words that match, or let the semantic channel see client descriptions. Either change touches client ranking (D-006). |
| F2 | The concept map has no trigger for these purposes, and the semantic channel stays below the 0.67 floor. | `proof of wealth`, `proof of employment`, `property documents` | Add `proof of wealth` to *source of wealth*, a *proof of employment* concept (payslip, employment contract) and a *property* concept (tenancy agreement, sale agreement, title deed). Check on a fresh held-out set, as TASK-046 did. |
| F3 | A client name plus a purpose. Documents do not contain their owner's name, and every word is required, so the name words filter the documents out. The client channel matches only the name. | `Maria Garcia proof of address`, `Emma Brown tax`, `Jane pension` | Owner-scoped search: when the leading words identify one client, run the remaining words against that client's documents. A new design decision. |

Held-out failures that are still open (from TASK-041's report, unchanged on v0.4.0):

| # | Cause | Query | Candidate follow-up |
|---|---|---|---|
| F4 | The concept map matches whole words, so the plural misses `identity document`. | `identity documents` | Match triggers on stemmed words. |
| F5 | The extra word `employee` becomes required context that the RSU grant letter does not hold. | `employee stock options` | Treat words outside a matched purpose as optional when the purpose matched. |

Passing but weak: `utility bill` returns only the electricity bill. The water and gas invoice is a
utility bill too, but evidence names never expand (D-005), and the label only needs one of the two.
