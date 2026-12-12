"""Scripted summarizer for hermetic service tests."""

import asyncio

from search_api.summaries import SummaryResult


class FakeSummarizer:
    def __init__(self, result: SummaryResult, *, delay_s: float = 0) -> None:
        self.calls: list[str] = []
        self._result = result
        self._delay_s = delay_s

    async def summarize(self, content: str) -> SummaryResult:
        self.calls.append(content)
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        return self._result
