"""Locate a passage in the extracted PDF without treating highlight markup as document text."""

import re
from bisect import bisect_right
from itertools import islice

from search_api.documents.chunker import OVERLAP, WORDS
from search_api.domain.search import PdfSource

EXCERPT = 300


def citation(
    text: str, starts: list[int], terms: list[str], highlight: str, ordinal: int | None
) -> PdfSource | None:
    if not starts:
        return None
    if ordinal is not None:
        # Semantic passages include the title and collapse whitespace. Use the original
        # word positions so repeated passages still lead to the winning chunk.
        first = ordinal * (WORDS - OVERLAP)
        words = list(islice(re.finditer(r"\S+", text), first, first + WORDS))
        if not words:
            return None
        start, stop = words[0].start(), words[-1].end()
    else:
        span = _literal_match(text, starts, terms, highlight)
        if span is None:
            return None
        start, stop = span
    page = bisect_right(starts, start)
    right = starts[page] - 1 if page < len(starts) else len(text)
    if ordinal is None:
        start = max(starts[page - 1], start - max(0, (EXCERPT - (stop - start)) // 2))
    else:
        right = min(right, stop)
    end = min(start + EXCERPT, right)
    return PdfSource(page=page, start=start, end=end, excerpt=text[start:end])


def _literal_match(
    text: str, starts: list[int], terms: list[str], highlight: str
) -> tuple[int, int] | None:
    for phrase in terms:
        match = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.IGNORECASE)
        if match:
            return match.span()

    # Stems and non-adjacent words may have no literal phrase. Find the page with
    # the most distinct highlighted words, centering on its least repeated word.
    marked = {word.casefold() for word in re.findall(r"<mark>([^<>]{1,200})</mark>", highlight)}
    if not marked:
        return None
    pages: dict[int, dict[str, tuple[int, int]]] = {}
    counts: dict[str, int] = {}
    for match in re.finditer(r"\w+", text):
        word = match.group().casefold()
        if word in marked:
            page = bisect_right(starts, match.start())
            pages.setdefault(page, {}).setdefault(word, match.span())
            counts[word] = counts.get(word, 0) + 1
    if not pages:
        return None
    best = max(pages.values(), key=len)
    return best[min(best, key=counts.__getitem__)]
