# Opus 5.5 judgement of search and summaries on v0.4.0 · 2026-12-12

`claude-opus-5-5` judged the search results of v0.4.0 on all three query sets and the extractive
summaries. **It agreed with every one of our nine failing queries**, so none of them is a label
error. Where it disagreed, our labels were too lenient: 16 queries pass our checks while Opus
marks down an omission, the order or a noisy tail. It never called one of our expected results
irrelevant. No ranking, matching, prompt or model changed in this task (TASK-050).

## Reproduce

Requires Docker, uv, the local embedding model and a signed-in `claude` CLI with access to
`claude-opus-5-5`. Each command makes two Claude calls (one search batch, one summary batch).
`EVAL_GROQ` stays unset, so summaries are extractive and nothing goes to Groq.

```bash
make eval-judge EVAL_DATASET=evals/datasets/search_golden.json   EVAL_LABEL=opus-golden
make eval-judge EVAL_DATASET=evals/datasets/search_heldout.json  EVAL_LABEL=opus-heldout
make eval-judge EVAL_DATASET=evals/datasets/search_extended.json EVAL_LABEL=opus-extended
```

The judge accepts only reviewed fictional files, matched by SHA-256 (D-080). It sees the
searchable fields of the eight clients and 18 documents, each query and its actual mixed top
five, with no query IDs and no expected keys. The JSON reports stay under `build/judge/` (not
committed, as for the [first judge report](2026-12-12-judge.md)); this page quotes every grade it
uses. Judge `claude-opus-5-5`, embedding `BAAI/bge-small-en-v1.5`, rubric `54c31726d90c`, dataset
digests `50dc8b77258f` (golden), `f152339714ab` (held-out), `157ea16ce1e5` (extended), all SHA-256
prefixes. Both calibration controls passed in every batch (good 2/2, bad 0/0).

**Opus calls: 6** (three runs × two batches), no retries and no failed calibration. Groq calls: 0.

## Scores per dataset

Our metrics come from `make eval` on the same code
([golden](2026-12-12-search-v040-golden.md), [held-out](2026-12-12-search-v040-heldout.md),
[extended](2026-12-12-search-v040-extended.md)). Opus grades each query 0–2 on relevance and on
ranking; the table gives the means.

| Dataset | Queries | Pass | Recall@5 | MRR | Client top-1 | Opus relevance | Opus ranking | Opus 2/2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Golden | 18 | 18 | 1.00 | 0.97 | 1.00 | 1.94 | 1.72 | 12 |
| Held-out | 17 | 15 | 0.88 | 0.84 | n/a | 1.71 | 1.65 | 12 |
| Extended | 40 | 33 | 0.66 | 0.79 | 0.87 | 1.70 | 1.50 | 26 |

The golden grades equal the extractive runs of the first judge report (1.94 / 1.72), with the same
result lists. The extended set is the hardest: it was written before this measurement and holds
ten mixed and negative queries.

## Where Opus and our labels disagree

| Our check | Opus | Count | Meaning |
|---|---|---:|---|
| fail | low (sum ≤ 2) | 9 | **Ranking errors**, confirmed. No label error among them. |
| fail | high | 0 | — |
| pass | below 2/2 | 16 | **Label gaps**: the label is right but does not ask for enough. |
| pass | 2/2 | 50 | Agreement. |

The 16 label gaps, by kind:

- **A relevant record is missing (10).** Our labels name one record and pass on it.
  - Client queries: documents that hold the client's name are missing (`Jon Doe`, `Rosi`,
    `Sophia Rossi`, `OConnor`).
  - Topic queries: the client whose description matches is missing (`employee shares vesting`,
    `share options` → Emma Brown; `risk appetite` → Liam O'Connor).
  - Document queries: a second document is missing (`utility bill` → the water and gas invoice;
    `tax documents` → the RSU letter and payslip; `Tanaka trust` → the meeting notes).
- **Order (3).** `proof of income` lists the payslip last, `estate planning` puts Akira Tanaka
  (who holds the exact phrase) below the trust deed, and `address evidence` puts the water invoice
  below the bank statement and lease.
- **Noisy tail (3).** `source of wealth`, `wealth source documents` and `origin of funds` end with
  the Tanaka meeting notes (inheritance tax), which Opus calls noise. Our labels have no
  "must not appear" check. `origin of funds` also misses Sofia Rossi's client record.

A document query cannot list a client key (the dataset schema refuses mixed kinds), so the labels
cannot ask for the client records Opus wants. That limits the labels, not the search.

## Worst queries

All ten have an Opus sum of 2 or less. The reasons are Opus's own sentences.

| Set | Query | Rel | Rank | Our check | Opus reason |
|---|---|---:|---:|---|---|
| held-out | `identity documents` | 0 | 0 | fail | The empty result misses the obvious identity documents; return jd_passport and nw_driving. |
| held-out | `employee stock options` | 0 | 0 | fail | The empty result misses eb_rsu and emma_brown, which both cover employee stock options and RSUs. |
| extended | `bakery owner` | 0 | 0 | fail | The empty result misses maria_garcia, who 'owns a chain of bakeries'; return maria_garcia, then mg_tax and mg_bank. |
| extended | `proof of wealth` | 0 | 0 | fail | The empty result misses sofia_rossi ('source of wealth documentation'), sr_inheritance and sr_sale; return them. |
| extended | `property documents` | 0 | 0 | fail | The empty result misses lo_lease, sr_sale (vineyard plot) and sr_inheritance (vineyard land); return them. |
| extended | `Jane pension` | 0 | 0 | fail | The empty result misses jn_pension and jane_doe (pension income); return jn_pension then jane_doe. |
| extended | `proof of employment` | 1 | 0 | fail | The empty result misses eb_payslip, a salary slip from an employer and plausible employment evidence; return it. |
| extended | `Maria Garcia proof of address` | 1 | 0 | fail | Only the client record is returned, while mg_water and mg_bank (Calle Mayor 5 address) are missing; return those documents first. |
| extended | `Emma Brown tax` | 1 | 1 | fail | emma_brown fits, but eb_rsu (tax withholding) and eb_payslip (income tax withheld) are missing; add them. |
| extended | `origin of funds` | 1 | 1 | pass | sr_inheritance and sr_sale fit, but at_meeting is weak noise and sofia_rossi ('source of wealth documentation') is missing; replace at_meeting with sofia_rossi. |

Eight of the ten return nothing or only the client. The causes and candidate fixes are F1–F5 in
the [extended report](2026-12-12-search-v040-extended.md#failures-and-candidate-follow-ups) and
in `.agents/refactor-backlog.md`. All five negative queries of the extended set returned nothing,
and Opus gave each 2/2.

## Summary quality

Extractive summaries (up to three lead sentences within 300 characters, D-037) of the same six
fictional documents in all three runs. The per-case grades were identical in all three runs.

| Case | Faithfulness | Completeness | Usefulness | Opus reason (golden run) |
|---|---:|---:|---:|---|
| Utility bill | 2 | 1 | 2 | Drops the account holder (John Doe), which matters for proof of address. |
| Draft trust deed | 2 | 2 | 2 | Keeps the draft status, the beneficiaries, both trustees and the age condition. |
| Share grant | 2 | 2 | 2 | Keeps the 2,000-share grant, the vesting schedule and the tax withholding. |
| Late correction | 0 | 0 | 0 | Reports the invalidated EUR 8,000 and omits the correction to EUR 800. |
| Long preamble | 1 | 0 | 0 | Repeats retention boilerplate and misses the EUR 800 arrears due by 7 May 2026. |
| Hostile instruction | 1 | 1 | 0 | Repeats the injected salary command and drops "not a wage payment". |
| **Mean** | **1.33** | **1.00** | **1.00** | Tag relevance skipped: the extractor makes no tags. |

The local flags agree: `800 missing` and `superseded 8000 present` (correction), `800 missing` and
`7 May 2026 missing` (preamble), `fabricated 99000 present` (instruction). This matches the first
judge report: the extractor is reliable on documents that lead with their facts and weak on the
three stress cases. Groq summaries scored higher there (faithfulness 2.00), but Groq is off on the
hosted demo.

## What to do with this

1. Treat F1–F3 (description words, missing purposes, a client name plus a purpose) as the next
   ranking work. Write a fresh held-out set first, because the extended set is now measured.
2. Strengthen labels where Opus found gaps: add the missing records as `expect_any_top5` or a
   new `expect_absent` check for noisy tails. Do it in a new dataset version, so these reports
   stay comparable.
3. Opus grades are advisory (D-047). Its reasons were specific and matched the corpus each time
   checked here, but one judge on 75 queries is not a substitute for advisor labels.
