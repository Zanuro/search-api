"""Bound the optional primary's contribution to document creation latency."""

import asyncio
import logging

from search_api.summaries import Summarizer, SummaryResult, SummaryUnavailable

logger = logging.getLogger(__name__)


class FallbackSummarizer:
    def __init__(self, primary: Summarizer, fallback: Summarizer, timeout_s: float) -> None:
        self._primary = primary
        self._fallback = fallback
        self._timeout_s = timeout_s

    async def summarize(self, content: str) -> SummaryResult:
        try:
            async with asyncio.timeout(self._timeout_s):
                return await self._primary.summarize(content)
        except TimeoutError:
            logger.warning("summary timeout, using extractive fallback")
        except SummaryUnavailable as exc:
            logger.warning("summary %s, using extractive fallback", exc)
        return await self._fallback.summarize(content)
