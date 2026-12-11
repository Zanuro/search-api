"""Trigram similarity (pure) computes what Postgres `pg_trgm.similarity()` returns.

Expected values were read from Postgres 17 (`SELECT similarity(a, b)`); the db lane re-checks
the same pairs against the real extension (`tests/db/test_trigram_parity.py`).
"""

import pytest

from search_api.search.trigram import similarity

PG_TRGM_SIMILARITY = [
    ("jon doe", "john doe", 6 / 11),
    ("jon doe", "jane doe", 5 / 12),
    ("akira", "akira tanaka", 6 / 13),
    ("neviswealth", "noah wealthy", 5 / 20),
    ("jo%oe", "john doe", 3 / 12),
    ("doe", "jane doe", 4 / 9),
]


@pytest.mark.parametrize(("a", "b", "expected"), PG_TRGM_SIMILARITY)
def test_matches_pg_trgm_similarity(a: str, b: str, expected: float):
    assert similarity(a, b) == pytest.approx(expected)


def test_word_order_does_not_matter():
    assert similarity("doe jon", "john doe") == similarity("jon doe", "john doe")


def test_letter_case_does_not_matter():
    assert similarity("JON DOE", "john doe") == similarity("jon doe", "john doe")


def test_identical_text_is_one_and_disjoint_text_is_zero():
    assert similarity("rossi", "rossi") == 1.0
    assert similarity("rossi", "tanaka") == 0.0


def test_text_without_letters_or_digits_is_zero():
    assert similarity("%_.", "john doe") == 0.0
    assert similarity("", "") == 0.0
