# 0010. Choose one summarizer for each environment

- Accepted on 2026-12-13
- Supersedes provider selection in [ADR 0003](0003-groq-summaries.md)

## Context

The [financial benchmark](../evals/069-local-summaries.md) found that Qwen3 4B
was fast enough for interactive local uploads on the test Mac. Requiring its
weights would add 2.5 GB to a fresh reviewer setup. Hosted uploads should use
GPT-OSS 20B while the serverless bundle stays small.

## Decision

Use Ollama on the host for explicit local Qwen runs. Vercel rejects that setting.
A Groq key selects GPT-OSS 20B when local Qwen is off. Both models receive the
same instructions and a bounded prefix of the document body. Both use the same
output checks. With no generator or after a failure, select sentences locally.
Local Qwen never retries through Groq.

## Consequences

The standard Docker setup works without credentials or a second model download.
Allow 30 seconds for a cold local model and five for hosted generation by default.
The source field distinguishes generated and extractive summaries. Existing rows
keep their summaries and tags. A model can still misstate facts or suggest
unsupported tags. Always check the original document.
