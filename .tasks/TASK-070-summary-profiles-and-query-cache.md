# Local Qwen, hosted GPT-OSS and bounded query embeddings

## Parent PRD
Ad hoc follow-up to TASK-069.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## Acceptance criteria
- [x] Run the benchmarked Qwen model on the host and preserve offline Docker startup.
- [x] Verify GPT-OSS 20B with the two fictional financial uploads.
- [x] Reuse only successful query embeddings with bounded memory and fresh database reads.
- [x] Check pagination, creation, deletion and search quality with and without generated tags.
