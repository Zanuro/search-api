# File imports · synchronous vs queued

**Keep both paths.** Small files can return a searchable document on the first
request. Large uploads benefit from a quick acknowledgement and recoverable
indexing. Queuing did little to change the total time to publication locally.
The live 84-page PDF returned a job id in **317 ms** and was first observed
ready at **11.26 s**.

## Local matched comparison

Run `make benchmark-imports` with Docker, Make and uv. The first run may download
two embedding models into `~/.cache/fastembed`. The [runner](../../evals/imports.py)
uses a fresh PostgreSQL 17 container with pgvector on a random loopback port and
removes it on exit. No Groq key, Ollama or existing application data is needed.

Median milliseconds on an Apple M3 Pro, two ONNX threads, warm models, one import
at a time. Each combination ran three times in shuffled order within each model
block, for 108 imports. [All 36 medians](072-imports.json) include parser time
and indicate which path the normal routing rules would select.

| Source pages | Format | Passages | BGE sync ready | BGE queue accepted | BGE queue ready | MiniLM queue ready |
|---:|---|---:|---:|---:|---:|---:|
| 1 | TXT | 1 | 31 | 5 | 36 | 22 |
| 1 | DOCX | 1 | 74 | 44 | 76 | 67 |
| 1 | PDF | 1 | 118 | 81 | 117 | 104 |
| 21 | TXT | 10 | 704 | 4 | 697 | 360 |
| 21 | DOCX | 10 | 736 | 45 | 748 | 406 |
| 21 | PDF | 10 | 779 | 87 | 780 | 448 |
| 84 | TXT | 38 | 2,687 | 6 | 2,650 | 1,360 |
| 84 | DOCX | 38 | 2,723 | 45 | 2,740 | 1,395 |
| 84 | PDF | 38 | 2,762 | 100 | 2,764 | 1,464 |

The [21-page sample](../samples/harbour-statements.pdf) supplied one page,
all pages or four repetitions. TXT and minimal DOCX fixtures contain identical
extracted text without page markers. The length labels refer to the source PDF.
They do not measure scans, varied layouts or unique content across 84 pages.

The timer starts with the capacity check and includes parsing. Both paths use
the actual application services with extractive summaries. The harness forces
each path locally for comparison. Queued acknowledgement ends when PostgreSQL
commits the job. Ready time runs from the same start through publication, with the
worker invoked immediately. Transport, multipart assembly, queue contention,
polling and model downloads are excluded. Every trial verified stored text, the
full-text match and passage count before deleting the document.

## Live verification on API 0.5.0

One sequential pass through the authenticated Vercel API with BGE Small, Neon
and GPT-OSS 20B on Groq. Each upload used a fictional client. These are HTTP
observations, separate from the local medians. Polls started one second apart
plus request time, so queued readiness is an upper bound. Every file was
retrieved and found via search. Temporary records were removed.

| Source pages | Format | HTTP | Acknowledged, ms | First ready, ms | Summary |
|---:|---|---:|---:|---:|---|
| 1 | TXT | 201 | 806 | 806 | Generated |
| 1 | DOCX | 201 | 847 | 847 | Generated |
| 1 | PDF | 201 | 955 | 955 | Generated |
| 21 | PDF | 202 | 280 | 3,531 | Generated |
| 21 | TXT | 201 | 2,442 | 2,442 | Generated |
| 21 | DOCX | 201 | 2,444 | 2,444 | Extractive |
| 84 | PDF | 202 | 317 | 11,263 | Generated |

The 21-page-equivalent DOCX produced a generated summary on a separate retry
in 2,462 ms. The cause of the first fallback was unconfirmed. In a separate
release check, a 5 MiB DOCX with a large media entry and very little text
transferred in two parts and indexed one passage. File size alone is a poor
estimate of embedding work.

## What to change

Keep the [current limits](../api.md#file-imports) for now. Page markers can
route equivalent text differently, as the 21-page example shows. If medium
uploads need a subsecond acknowledgement, test queuing at **10 passages**
alongside the existing size and page limits. Test more varied inputs and
concurrent users before choosing a cutoff.

MiniLM reduced the 84-page PDF's local queued completion time by about 47%.
This measurement covers indexing speed only. The [retrieval evaluation](2026-12-12-embeddings.md)
found that the two models need different similarity thresholds. Keep BGE Small
on the deployed index until a broader financial retrieval test justifies
re-embedding all stored documents and recalibrating the threshold.
