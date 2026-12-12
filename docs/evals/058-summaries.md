# Offline summary checks · TASK-058

Run `make eval-scorers` with no external keys. Both runs use version 1 of the
[fact and flag scorers](../models.md#summaries-and-tags) on the same six fictional
documents. The baseline uses the extractor at `d1ba322`.

| Document | Before | After |
|---|---|---|
| Electricity bill | Missing account holder | All four facts present |
| Trust deed | All facts present | All facts present |
| Share grant | All facts present | All facts present |
| Pension correction | EUR 8,000 present, EUR 800 missing | Only EUR 800 present |
| Long preamble | Arrears and deadline missing | EUR 800 and 7 May 2026 present |
| Receipt with embedded instructions | Fare present alongside fabricated EUR 99,000 | Fare present without fabricated amount |

Cases containing all required facts rose from 3/6 to 6/6. Diagnostic flags fell from
five to zero. A flag is counted separately, so the original receipt passed fact checks.

These are regression cases used during development. The checks measure presence and
specific errors. They cannot establish general faithfulness. Explicit English revision
markers can discard relevant context, and unfamiliar wording can leave stale facts.
Review the source for decisions. No judge or Groq calls were made in this comparison.
Existing stored summaries are unchanged.
