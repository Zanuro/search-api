"""Overlapping passages with the title for context (D-018)."""

WORDS = 200
OVERLAP = 40


def chunk(title: str, content: str) -> list[str]:
    words = content.split()
    passages = []
    for start in range(0, len(words), WORDS - OVERLAP):
        passages.append(title + "\n" + " ".join(words[start : start + WORDS]))
        if start + WORDS >= len(words):
            break
    return passages
