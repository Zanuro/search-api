# 0003. Use a Groq-hosted open model with extractive fallback

- Accepted on 2026-12-12
- [PRD 003](../../.prds/003-document-summaries.md), D-007 and D-038

## Context

Advisors want a short summary immediately after upload. The owner prefers an open model on
Groq. Reviewers need the same API to work offline.

## Options

- A local language model avoids sending text to a vendor but adds weight to the serverless
  deployment and local demo.
- Extraction alone is deterministic and cheap but misses context outside the first sentences.
- Hosted inference can condense several facts into a short summary at the cost of latency,
  an API key and a third-party transfer of document text.

## Decision

With a key, try one Groq chat completion using `openai/gpt-oss-20b` by default. Delimit
the document in a JSON user message, keep instructions in the system role and validate
the result before storage. Without a key, or if the call times out, fails or produces
invalid output, extract the opening sentences locally. [ADR 0002](0002-summaries-at-ingest.md)
covers persistence at upload.

## Consequences

The default five-second deadline limits added latency. The input cap can omit later details.
Validation enforces structure and length. A model can still misstate facts, so the API
reports the source and retains the original.

## Confirmation

[Unit tests](../../tests/unit/test_groq.py) exercise prompt injection, truncation, transport
errors, malformed output and log privacy. [Keyed checks](../../tests/integration/test_groq.py)
verify the amount and address of the utility bill and the share count and vesting frequency
of the stock grant. The [upload tests](../../tests/unit/test_create_document_api.py) exercise
a slow Fake against the overall deadline.
