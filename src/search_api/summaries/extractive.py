"""Deterministic lead sentences, no model or network required."""

import re

from search_api.summaries import SummaryResult

MAX_CHARS = 300
MAX_SENTENCES = 3
_BOUNDARY = re.compile(r"(?<=[.!?]) ")


class ExtractiveSummarizer:
    async def summarize(self, content: str) -> SummaryResult:
        text = " ".join(content.split())
        sentences = _BOUNDARY.split(text, maxsplit=MAX_SENTENCES)[:MAX_SENTENCES]
        summary = sentences[0][:MAX_CHARS]
        for sentence in sentences[1:]:
            if len(summary) + 1 + len(sentence) > MAX_CHARS:
                break
            summary += " " + sentence
        return SummaryResult(summary=summary, source="extractive", tags=[])
