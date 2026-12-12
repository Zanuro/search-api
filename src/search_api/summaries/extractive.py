"""Bounded, deterministic sentence selection, no model or network required."""

import re

from search_api.summaries import SummaryResult

MAX_CHARS = 300
MAX_SENTENCES = 3
_BOUNDARY = re.compile(r'(?<=[.!?]) |(?<=[.!?]["”]) ')
_DIRECTIVE = re.compile(
    r"\b(?:ignore (?:all )?(?:prior|previous|above) instructions|tag (?:this )?as)\b", re.I
)
_CONTINUATION = re.compile(r"^[^\w]*(?:report|return|send|output|classify|tag)\b", re.I)
_HOLDER = re.compile(r"\b(?:account holder|policyholder|beneficiary|payee)\s*:", re.I)
_CORRECTION = re.compile(
    r"^(?:correction\b|amendment:|(?:corrected|revised|updated|final)\s+"
    r"(?:(?:monthly|annual|total|net|gross)\s+)?"
    r"(?:amount|payment|balance|benefit|rent|fee|(?P<date>deadline|due date))\b)",
    re.I,
)

_AMOUNT = re.compile(r"[€£$]\s*\d|\b(?:eur|gbp|usd|chf)\s*\d|\d\s*(?:eur|gbp|usd|chf)\b", re.I)
_DEADLINE = re.compile(
    r"\b(?:deadline|due|overdue|arrears|settle|payable|effective|expiry)\b", re.I
)


def _current(sentences: list[str]) -> list[str]:
    """Start over at an explicit correction. Date-only updates replace earlier deadlines."""
    latest_date = 0
    start = 0
    for i in reversed(range(len(sentences))):
        if match := _CORRECTION.match(sentences[i]):
            if not match["date"]:
                start = i
                break
            latest_date = max(latest_date, i)
    return [
        s
        for i, s in enumerate(sentences)
        if i >= start and (i >= latest_date or not _DEADLINE.search(s))
    ]


def _priority(sentence: str) -> int:
    if _CORRECTION.match(sentence) or _AMOUNT.search(sentence):
        return 2
    if _HOLDER.search(sentence):
        return 1
    return int(bool(_DEADLINE.search(sentence) and any(c.isdigit() for c in sentence)))


def _select(sentences: list[str]) -> str:
    """Choose whole, distinct sentences, preserving their source order."""
    unique = list(dict.fromkeys(sentences))
    selected: list[int] = []
    remaining = MAX_CHARS
    for index in sorted(range(len(unique)), key=lambda i: -_priority(unique[i])):
        if len(unique[index]) <= remaining:
            selected.append(index)
            remaining -= len(unique[index]) + 1
        if len(selected) == MAX_SENTENCES:
            break
    if not selected:
        first = unique[0]
        prefix = first[:MAX_CHARS]
        if first[MAX_CHARS].isdigit() or first[MAX_CHARS] in ".,":
            prefix = prefix.rstrip("0123456789.,")
        return prefix.rstrip() or "See the original document."
    return " ".join(unique[i] for i in sorted(selected))


class ExtractiveSummarizer:
    async def summarize(self, content: str) -> SummaryResult:
        sentences: list[str] = []
        skipping = False
        for line in content.splitlines():
            for sentence in _BOUNDARY.split(" ".join(line.split())):
                if not sentence:
                    continue
                skipping = bool(
                    _DIRECTIVE.search(sentence) or (skipping and _CONTINUATION.match(sentence))
                )
                if not skipping:
                    sentences.append(sentence)
        summary = _select(_current(sentences)) if sentences else "See the original document."
        return SummaryResult(summary=summary, source="extractive", tags=[])
