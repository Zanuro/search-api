# Richer playground sample generator: varied people, KYC documents and company domains

## Parent PRD
../.prds/006-audit-fixes.md

## Status
- [x] Todo
- [x] In Progress
- [x] Done

## What to build
Owner request. The playground's **Sample generator** picks one of four fixed personas, always creates
exactly two documents and gives every client a `first.last.<tag>@example.org` email, so a reviewer
cannot explore domain search, varied KYC documents or clients with many documents. (1) Combine a
larger pool of fictional first and last names, occupations, goals, cities and amounts at random.
Draw document types from the KYC purposes the concept map understands (proof of address, identity,
income, source of wealth, investment and KYC questionnaires), each with a short realistic body that
names its purpose, so `address proof`, `proof of income` or `source of wealth` find it. (2) A random
number of documents (1–5) with a count control, **Add document** and **Re-roll documents** before
creating, and a hint that names the writes the sample uses (1 + N; D-069: 30 writes an hour). (3)
Emails on clearly fictional firm domains across several TLDs, plus common personal providers, and a
**Same company as last sample** option so a domain search returns several clients; the uniqueness
tag stays and the domain word matches under D-061. (4) Optional free-text social links (D-068).
(5) Keep the generator pure and deterministic under a seeded random source (its own ES module),
the strict CSP and text-only DOM insertion, the mobile layout; after creation prefill a useful
search (the domain word or a purpose) and offer this sample's searches.

## Acceptance criteria
- [x] The generator is a pure ES module served from the playground assets; the same seed gives the same sample, and many seeds give varied names, cities, firms, TLDs, personal providers, document types and purposes
- [x] The document count can be chosen from 1 to 5 (default random), documents can be added up to 5 and re-rolled, and the hint names the writes (1 + N) the sample will use
- [x] No generated email uses `example.org`; every email keeps a uniqueness tag; **Same company as last sample** reuses the last firm domain
- [x] On the disposable stack a created sample is found by its domain word, and every generated document type is found by its purpose phrase
- [x] After creation the search box holds the domain word (or a purpose for personal emails) and the results offer this sample's searches
- [x] The page keeps its CSP, inserts data only as text and has no horizontal scroll at 390 px
- [x] Docs updated: `docs/demo.md`, the walkthrough demo script, `docs/development-history.md`, D-081 (and D-082 if needed)
- [x] `make check && make test` green locally **and** `make docker-test` green; `make test-playground` green

## Testing approach
- Red → green → refactor (`/tdd`), one acceptance criterion at a time. Static checks in `tests/unit/test_playground.py`; the generator module and the UI flow in the Playwright checks of `make test-playground` against a disposable stack (no node toolchain).
- Follow `.agents/docs/task-verification-playbook.md` for the `Verified:` block.

## Blocked by
- [x] TASK-048

## User stories addressed
- User story #4 (a reviewer can explore the service in the playground)
