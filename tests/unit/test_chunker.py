from search_api.documents.chunker import chunk


def test_chunks_repeat_the_title_and_overlap_without_a_redundant_tail():
    words = [str(n) for n in range(360)]
    assert chunk("Report", "  ".join(words)) == [
        "Report\n" + " ".join(words[:200]),
        "Report\n" + " ".join(words[160:]),
    ]
    assert chunk("Bill", "  Paid.\n") == ["Bill\nPaid."]
