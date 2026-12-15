# Extended search evals, an Opus judgement and English-only language guidance

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Owner request 2026-12-12, after v0.4.0 went live. Three parts, plus an owner addition:

1. **More golden-style tests, written before measuring and never tuned on.** Commit
   `evals/datasets/search_extended.json`: 30–40 fictional queries over the golden seed data. It mixes
   client lookups (names, partial names, typos, email fragments, company domains, description
   topics), document lookups (KYC purposes and paraphrases: proof of address, identity, income,
   wealth, tax, employment, property; exact titles), mixed queries naming a client plus a purpose,
   and negatives that must return nothing. Same schema as `search_golden.json`/`search_heldout.json`,
   with a unit test that validates it against the seed. Run `make eval` on golden, held-out and
   extended on current main (v0.4.0) and commit the reports under `docs/evals/`. No ranking or
   matching code changes: failures become candidate follow-ups in the report and in
   `.agents/refactor-backlog.md`.
2. **An independent Opus 5.5 judgement.** Run `make eval-judge` (local Claude CLI,
   `claude-opus-5-5`, extractive summaries only, no Groq) on the golden, held-out and extended
   sets; add a small dataset option test-first if the harness takes only one set. Write
   `docs/evals/<date>-judge-opus.md`: Opus relevance per dataset, where Opus disagrees with our
   labels (label errors vs ranking errors), the worst queries with Opus's one-line reasons, summary
   quality scores and the number of Opus calls.
3. **Language guidance, docs only.** D-079 "Search stays English-only; switch criteria by
   language", based on the TASK-049 embedding benchmark. README limitations gain a "Languages"
   line, the walkthrough a panel answer, and `docs/deployment.md` "Deploying this version" records
   that production has served 0.4.0 since 2026-12-12 (deployed after TASK-048, migration 0010,
   live smoke 8/8).
4. **Owner addition: "Models tested".** One findable page, `docs/models.md`, linked from the README
   and the walkthrough and covered by the link check: every embedding model that ran (dimension,
   MRR per set at its best cut-off, fits Vercel, memory, licence, verdict), the skipped models by
   reason, the summary models and prompts compared, the extractive fallback and the Opus judge,
   plus how every metric and scorer works and the limits of these scores.

## Acceptance criteria
- [x] `evals/datasets/search_extended.json` holds 30–40 fictional queries over the golden seed (client, document, mixed and negative queries), committed before any measurement, and a unit test validates it against the seed
- [x] Golden, held-out and extended `make eval` reports on v0.4.0 are committed under `docs/evals/`; failures are listed as follow-ups in the report and `.agents/refactor-backlog.md`; no ranking or matching code changed
- [x] The judge can be pointed at any reviewed dataset (test-first); it judged all three sets with extractive summaries and no Groq call
- [x] `docs/evals/<date>-judge-opus.md` gives Opus scores per dataset, label disagreements, the worst queries with reasons, summary scores and the Opus call count, with no secrets
- [x] D-079 records English-only search and per-language switch criteria; README, walkthrough and deployment docs updated
- [x] `docs/models.md` lists every model tested and defines every scorer and metric, with limits; linked from the README and walkthrough and checked by the link test
- [x] Touched files pass the conformance checklist (`.agents/skills/python-design-patterns/SKILL.md` § Conformance checklist), or deferrals are logged to `.agents/refactor-backlog.md`
- [x] Every failure path the slice touches has a specific exception, a problem+json response or labelled startup message, and a failing-first test
- [x] Docs updated: `docs/development-history.md` entry; a D-NNN entry for each choice between alternatives (supersede, never edit); `docs/evals/README.md` and `docs/development.md`
- [x] `make check && make test` green locally **and** `make docker-test` green
- [x] Diff conforms to `.agents/docs/review.md`

## Testing approach
- Red → green → refactor (`/tdd`) for the dataset test and the judge option. The eval and judge runs are the runtime verification: record the commands and headline numbers in the `Verified:` block.
- Follow `.agents/docs/task-verification-playbook.md`.

## Blocked by
- [x] TASK-048

## User stories addressed
- User stories #6 (matching is measured where it runs)
