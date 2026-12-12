# PRD 003 — Document summaries (and enrichment tags that feed search)

Status: completed 2026-12-12 · Depends on: PRD 001 (PRD 002 for the enrichment slice) · Decisions: D-007,
D-008, D-009 · Requirements: `docs/SCOPE.md` R11 (optional in the brief)

## Problem Statement

Advisors skim many documents; they want a quick summary of what a document says without reading it
all. Reviewers must still be able to run everything offline with no API keys.

## Solution

Every document gets a short summary when it is created. With a Groq API key the summary comes from
an open-weight model hosted on Groq (`openai/gpt-oss-20b` by default); without a key, or when Groq
fails or is slow, a deterministic extractive summary is used instead and the response says which
one it is. The same LLM call also returns the document type and what it can be used as (e.g.
*utility bill*, *proof of address*), stored as tags and indexed for search.

## User Stories

1. As an advisor, I want each document to come with a 1–3 sentence summary, so that I can skim.
2. As an advisor, I want summaries shown in document responses and search hits, so that I see them
   where I already look.
3. As an advisor, I want to know whether a summary was written by an AI model or extracted from
   the text, so that I know how much to trust it.
4. As an advisor, I want document upload to succeed even when the AI service is down or slow, so
   that my work is never blocked by an optional feature.
5. As an advisor, I want summaries never to invent facts that aren't in the document (amounts,
   names, dates), so that I can rely on them.
6. As an advisor, I want documents tagged with their type and purpose (e.g. proof of address), so
   that search finds them by purpose even when the concept map doesn't know the document type.
7. As a reviewer, I want the whole stack to work with no Groq key, so that I can evaluate offline.
8. As a reviewer, I want to enable the AI summary by setting one environment variable, so that I
   can see the LLM path.
9. As an operator, I want the model name, timeout and max input length configurable, so that I can
   trade quality, cost and latency.
10. As an operator, I want LLM failures logged with a reason (timeout, HTTP error, invalid output)
    but without document content, so that I can debug without leaking client data.
11. As a developer, I want the summarizer behind a port with a Fake, so that unit tests never call
    the network.
12. As a developer, I want an eval showing whether enrichment tags improve search, so that we keep
    them only if they help.

## Technical Context

- PRD 001: document create flow (`DocumentService`), Document model, migrations.
- PRD 002: `search_tsv` weights (tags at weight B), golden eval (`make eval`).
- Groq exposes an OpenAI-compatible Chat Completions API (`https://api.groq.com/openai/v1`); models
  are referenced as `openai/gpt-oss-20b` / `openai/gpt-oss-120b`. JSON output requested via
  response format; validated by Pydantic regardless.
- Settings: `SEARCH_API_GROQ_API_KEY` (secret), `SEARCH_API_SUMMARY_MODEL`,
  `SEARCH_API_SUMMARY_TIMEOUT_S` (default 5), `SEARCH_API_SUMMARY_MAX_INPUT_CHARS` (default 12,000).

## Implementation Contract

- Document responses gain `summary` (string) and `summary_source` (`llm` | `extractive`), and
  `tags` (list of short lowercase phrases, possibly empty). Search document hits include `summary`.
- `POST /clients/{id}/documents` never fails because of summarisation: any summarizer error →
  extractive fallback, document still `201`.
- LLM output must parse into the expected schema (summary ≤ 600 chars, ≤ 8 tags each ≤ 40 chars);
  otherwise it is discarded (fallback) — never stored raw.
- Prompt: document text goes in the user role only, delimited; instructions forbid adding facts not
  present; the system prompt and schema cannot be altered by document content (prompt-injection
  test with a document that says "ignore previous instructions").
- Content sent to the LLM is truncated to the configured max chars; no client PII beyond the
  document text itself is sent (no names/emails from the client record).
- Extractive summary: first sentences up to ~300 chars, deterministic.

## Implementation Decisions

- `summaries/` package: `Summarizer` port returning a typed `SummaryResult(summary, tags, source)`;
  adapters: `GroqSummarizer` (httpx async, OpenAI-compatible endpoint), `ExtractiveSummarizer`,
  `FallbackSummarizer` (tries primary, falls back on typed errors), `FakeSummarizer` (scripted).
- Factory picks Groq+fallback when the key is set, extractive otherwise.
- Migration adds `summary`, `summary_source`, `tags` to `documents`; tags indexed in `search_tsv`
  at weight B.
- Synchronous call at ingest with timeout (D-008).

## Architecture Decision Notes

### Groq-hosted open model with extractive fallback
Status: ready
Archive action: create ADR if shipped

Decision:
Summaries via Groq `openai/gpt-oss-20b` (configurable) behind a `Summarizer` port; extractive
fallback when unkeyed or failing (D-007).

Context:
Owner asked for an open-source model on Groq; reviewers must run offline.

Alternatives considered:
- Closed models (Claude/OpenAI): owner preference for open models. Local Ollama: heavy for
  reviewers and Vercel. No summary: optional, but cheap behind a port.

Consequences:
- Positive: fast, cheap, optional.
- Negative: extra secret in deploy.
- Risks: hallucinated facts → instruction + eval spot-check; schema validation.

Confirmation:
Unit tests with Fake; integration test with real key (skips without); README shows both sources.

Missing info:
None

### Summaries computed at ingest, synchronously
Status: ready
Archive action: create ADR if shipped

Decision:
Summarise once during document create with a timeout; store the result (D-008).

Context:
Vercel serverless does not reliably run background work after the response.

Alternatives considered:
- On-demand summary endpoint with cache: slow first read. Queue + worker: extra infra.

Consequences:
- Positive: free reads; summaries can feed search.
- Negative: slower create (≤ timeout).
- Risks: Groq latency spikes → timeout + fallback.

Confirmation:
Test: slow Fake beyond timeout → 201 with `summary_source=extractive`.

Missing info:
None

### Enrichment tags indexed for search
Status: ready
Archive action: create ADR if shipped

Decision:
The summary call also returns `doc_type`/purpose tags, indexed in FTS at weight B (D-009).

Context:
Generalises beyond the curated concept map.

Alternatives considered:
- Concept map only: misses unseen document types.

Consequences:
- Positive: better recall for unknown types. Negative: tags only when keyed.
- Risks: noisy tags hurt precision → kept only if `make eval` with tags ≥ without.

Confirmation:
Eval report comparing with/without tags committed in `docs/evals/`.

Missing info:
None

## Testing Decisions

- Unit: extractive summarizer (sentence boundaries, short/long docs, unicode); fallback chain
  (timeout, HTTP error, invalid JSON, schema violation → extractive, error reason logged); Groq
  adapter request shape and response parsing with an httpx mock transport; document API returns
  summary fields; prompt-injection document yields schema-valid output or fallback.
- Integration (keyed): real Groq call on two golden documents; summary mentions key facts, tags
  include the expected purpose.
- Eval: `make eval` with and without tags (requires key) → decision recorded.
- The implementation must satisfy `.agents/docs/review.md` (standing criterion on every task).

## Task Planning Notes

1. Summarizer port + extractive adapter end to end: documents get `summary`/`summary_source`.
2. Groq adapter + fallback chain + settings + integration test.
3. Enrichment tags → indexed for search → eval comparison (depends on PRD 002 semantic slice).
4. Broad regression check.

## Out of Scope

Re-summarising on document update (no update endpoint), streaming, multi-document summaries,
summary translation.

## Further Notes

If time is short, ship slices 1–2 only; enrichment (slice 3) is the first cut (docs/SCOPE.md).
