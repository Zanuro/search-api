"""Query normalisation: what the advisor typed → the text search matches on."""

import pytest

from search_api.search.normalizer import fold, is_searchable, normalize_query


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("NevisWealth", "NevisWealth"),
        ("  Jane   Doe \n", "Jane Doe"),
        ("Jane\tDoe", "Jane Doe"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_trims_and_collapses_whitespace(raw, expected):
    assert normalize_query(raw) == expected


def test_compatibility_forms_fold_to_plain_letters():
    # Full-width letters (as typed with an Asian keyboard) are the same word.
    fullwidth = "".join(chr(ord(char) + 0xFEE0) for char in "NevisWealth")

    assert normalize_query(fullwidth) == "NevisWealth"


def test_control_characters_become_spaces():
    # Postgres text cannot hold NUL; other control characters are never meaningful in a query.
    assert normalize_query("jane\x00doe\x07") == "jane doe"


def test_accents_and_case_are_kept_for_display():
    assert normalize_query("María García") == "María García"


@pytest.mark.parametrize("query", ["NevisWealth", "o'connor", "%a", "42", "María"])
def test_text_with_a_letter_or_digit_is_searchable(query):
    assert is_searchable(query)


@pytest.mark.parametrize("query", ["%", "_", "'", "@", ".", "--", "😀", "' ; --"])
def test_punctuation_and_symbols_alone_are_not_searchable(query):
    # Every email has "@" and "."; searching for them would match every client.
    assert not is_searchable(query)


@pytest.mark.parametrize(("raw", "expected"), [("María GARCÍA", "maria garcia"), ("Jon", "jon")])
def test_fold_lowers_case_and_drops_accents(raw, expected):
    assert fold(raw) == expected
