"""Trigram similarity (pure): the in-memory Fake's copy of Postgres `pg_trgm.similarity()`.

pg_trgm splits text into words (runs of letters and digits), lowercases each, pads it with two
spaces in front and one behind (`doe` → `  doe `) and takes every 3-character window. Similarity
is the shared trigrams over all distinct trigrams of both texts (Jaccard), 0-1.
"""

import re

_WORD = re.compile(r"[^\W_]+")


def similarity(a: str, b: str) -> float:
    """pg_trgm `similarity(a, b)`: 1.0 for the same words, 0.0 when nothing is shared."""
    left, right = _trigrams(a), _trigrams(b)
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _trigrams(text: str) -> set[str]:
    padded = (f"  {word} " for word in _WORD.findall(text.lower()))
    return {word[i : i + 3] for word in padded for i in range(len(word) - 2)}
