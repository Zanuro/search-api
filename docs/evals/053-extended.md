# Search eval — 2026-12-12 — TASK-053 extended

Dataset `evals/datasets/search_extended.json` (version 1), run by `make eval`. Targets: [`docs/SCOPE.md`](../SCOPE.md) § Quality targets. Ranks are positions in the one mixed list `GET /search` returns (decision D-034).

| Metric | Target | Actual | Met |
|---|---|---|---|
| Document recall@5 | ≥ 0.90 | 0.82 | ❌ |
| MRR | ≥ 0.70 | 0.84 | ✅ |
| Client top-1 accuracy | ≥ 0.90 | 0.87 | ❌ |

36 of 40 queries pass all their expectations.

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
| x-mixed-garcia-address | document | Maria Garcia proof of address | ✅ | mg_bank 2, mg_water 3 | maria_garcia, mg_bank, mg_water |
| x-mixed-brown-tax | document | Emma Brown tax | ✅ | eb_rsu 3, eb_payslip 2 | emma_brown, eb_payslip, eb_rsu |
| x-mixed-tanaka-trust | any | Tanaka trust | ✅ | akira_tanaka 1, at_trust 2 | akira_tanaka, at_trust, at_meeting |
| x-mixed-jane-pension | document | Jane pension | ✅ | jn_pension 1 | jn_pension |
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
