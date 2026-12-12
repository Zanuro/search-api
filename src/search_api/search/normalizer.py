"""Query normalisation (pure): what the advisor typed → the text search matches on."""

import unicodedata

QUERY_MAX_CHARS = 200


def normalize_query(raw: str) -> str:
    """NFKC-folded, control characters as spaces, whitespace trimmed and collapsed.

    Letter case and accents are kept: matching is case-insensitive downstream, and the text is
    echoed back in `matched_terms`.
    """
    folded = unicodedata.normalize("NFKC", raw)
    spaced = "".join(" " if unicodedata.category(char) == "Cc" else char for char in folded)
    return " ".join(spaced.split())


def is_searchable(query: str) -> bool:
    """True when the query has a letter or digit; symbols alone (`@`, `.`, `%`) match nothing."""
    return any(char.isalnum() for char in query)


def fold(text: str) -> str:
    """Lower case without accents: `María` → `maria` (Python's stand-in for `search_fold`)."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))
