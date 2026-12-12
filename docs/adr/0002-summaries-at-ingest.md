# 0002. Compute document summaries during upload

- Status: accepted
- Date: 2026-12-12
- Source: [PRD 003](../../.prds/003-document-summaries.md), D-008 and D-037

## Context

Advisors need a summary in the first search after a successful upload. A serverless
request may end before a background job finishes. Uploads must work offline.

## Options

- Generating on first read adds latency and requires coordinating concurrent reads.
- A queue and worker let uploads finish earlier but add infrastructure and a pending state.
- Computing once at ingest adds upload latency and makes the summary immediately available.

## Decision

After validating the client, call the summarizer with document text alone. Persist the
result, source and tags in the same transaction as the document and its chunks. Reads
and both search channels reuse the stored text. The offline extractor needs no network.
Bound an optional primary's wait and switch to local extraction on timeout.

## Consequences

Upload pays the cost of summarization. Changes to the extractor only affect future uploads
unless we backfill. Migration 0008 fills existing rows during the upgrade.

## Confirmation

[API tests](../../tests/unit/test_create_document_api.py) verify one call across creation,
read and search, and a slow Fake exceeding the deadline still produces a 201 with an
extractive summary. The production path in TASK-013 uses the local extractor directly.
