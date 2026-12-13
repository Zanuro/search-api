# 0011. Run file imports on the existing API and PostgreSQL

- Accepted on 2026-12-13
- Extends [ADR 0002](0002-summaries-at-ingest.md) for queued files and
  [ADR 0007](0007-postgres-storage.md) for temporary upload storage

## Context

The assignment specifies JSON text and a synchronous 201 response. Advisors
also have PDFs, Word documents and text files. A
[Vercel Function](https://vercel.com/docs/functions/limitations) has a 4.5 MB
payload limit. Larger files can also exceed one invocation's compute budget.
The deployment must fit on Vercel and Neon.

## Options

A separate object store and queue would handle higher volumes at the cost of
another service and a second retention policy. Sending every file in one request
would rule out larger statements. Keeping the work only in a background task
would lose unfinished imports on a process restart.

## Decision

Keep JSON creation unchanged. [The file route](../api.md#file-imports) accepts
sequential 4 MiB parts for larger files. PostgreSQL temporarily holds up to
three active transfers. The server validates and extracts text before acknowledging
a job. It uses a short-lived parser process with a timeout for PDF and DOCX.
Linux also bounds parser memory and CPU time. No OCR or permanent binary archive.

Small documents use normal creation. Large files get a job id and a 202.
A worker on the API uses short transactions and an expiring lease. It commits
groups of 32 passage vectors to a staging table. No connections are held while
the models run. The document and vectors become visible together. Polls can
resume work. Local Uvicorn runs recovery every minute. A daily Vercel cron
request cleans abandoned uploads and can advance one outstanding job.

## Consequences

The [diagram](../architecture.md#file-imports) shows the restart path. The
worker shares CPU with search. Polling is important for prompt recovery on
Vercel. Staging large files increases database traffic and temporary space.
Reconsider a dedicated ingestion service for bulk or higher-volume use.
