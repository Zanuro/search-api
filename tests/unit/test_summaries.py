"""Offline summaries of validated nonblank content."""

import pytest
from pydantic import ValidationError

from search_api.summaries import SummaryResult
from search_api.summaries.extractive import ExtractiveSummarizer


async def test_extracts_up_to_three_lead_sentences_without_splitting_amounts():
    text = "  Due €1.25.\nPaid?  Yes! Ignore this. "
    result = await ExtractiveSummarizer().summarize(text)
    assert result.summary == "Due €1.25. Paid? Yes!"


async def test_excludes_a_sentence_that_would_overrun_the_character_budget():
    text = "Paid. " + "x" * 295
    result = await ExtractiveSummarizer().summarize(text)
    assert result.summary == "Paid."


async def test_long_unbroken_unicode_text_is_bounded_in_characters():
    result = await ExtractiveSummarizer().summarize("漢" * 100_000)
    assert result.summary == "漢" * 300


async def test_keeps_a_single_character_even_after_long_leading_whitespace():
    result = await ExtractiveSummarizer().summarize(" " * 99_999 + "€")
    assert result.summary == "€"


def test_tag_limit_applies_after_unicode_case_conversion():
    with pytest.raises(ValidationError):
        SummaryResult(summary="A bill.", source="llm", tags=["İ" * 21])
