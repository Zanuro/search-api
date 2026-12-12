# Advisory quality checks with an Opus judge

## Parent PRD
Ad-hoc user request following PRDs 002 and 003.

## Status
- [ ] Todo
- [ ] In Progress
- [x] Done

## What to build
Evaluate whether prompts, models or ranking need adjustment on fixed fictional inputs.
Keep the application and deterministic eval unchanged.

## Acceptance criteria
- [x] Run all 18 queries on a fresh eval database. Judge relevance and ordering blind to expectations.
- [x] Judge summary faithfulness, completeness, usefulness and available tags on shared examples, including hard cases, with extractive and opt-in Groq adapters.
- [x] Validate bounded, isolated Opus calls, check positive and negative controls separately and fail closed on missing or invalid evidence.
- [x] Produce labelled, comparable reports and document observed issues and recommendations.
- [x] Pass local and Docker gates and verify the real command.

## Blocked by
None.
