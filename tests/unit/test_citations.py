from search_api.search.citations import citation


def test_citation_skips_blank_pages_and_preserves_unicode_offsets():
    text = "🍎 account\n\n" + "x " * 200 + "RÉF-009 " + "y " * 200
    source = citation(text, [0, 10, 11], ["réf-009"], "", None)
    assert source and source.page == 3 and "RÉF-009" in source.excerpt
    assert source.excerpt == text[source.start : source.end]
    assert len(source.excerpt) <= 300


def test_stemmed_match_uses_actual_word_and_does_not_invent_missing_evidence():
    text = "Notebook\nA row of books"
    source = citation(text, [0, 9], ["book"], "<mark>books</mark>", None)
    assert source and source.page == 2 and source.excerpt == "A row of books"
    assert citation(text, [0, 9], ["missing"], "", None) is None


def test_semantic_citation_starts_at_the_winning_passage_and_stays_on_its_page():
    text = "a " * 159 + "a\nsecond\nthird"
    source = citation(text, [0, 320, 327], [], "", 1)
    assert source and source.page == 2 and source.excerpt == "second"


def test_repeated_bill_heading_does_not_hide_the_page_with_the_reference():
    text = "Electricity bill 71\nElectricity bill September HARBOUR2021"
    marked = "<mark>bill</mark> September <mark>HARBOUR2021</mark>"
    source = citation(text, [0, 20], ["bill HARBOUR2021"], marked, None)
    assert source and source.page == 2 and "HARBOUR2021" in source.excerpt
