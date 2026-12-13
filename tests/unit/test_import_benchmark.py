"""Equivalent upload fixtures and distinct acknowledgement and publication measurements."""

from evals.imports import fixtures, median_rows
from search_api.uploads.extract import extract


def test_the_three_formats_produce_identical_text_and_hit_real_routing_boundaries():
    cases = fixtures()
    for pages in (1, 21, 84):
        variants = cases[pages]
        assert set(variants) == {"pdf", "docx", "txt"}
        bodies = {k: extract(f"bill.{k}", "bill", raw) for k, raw in variants.items()}
        assert len({doc.content for doc, _ in bodies.values()}) == 1
        assert {k for k, (_, queued) in bodies.items() if queued} == {
            1: set(),
            21: {"pdf"},
            84: {"pdf", "docx", "txt"},
        }[pages]
        if pages > 1:
            assert "HARBOUR2021" in bodies["pdf"][0].content


def test_report_preserves_the_difference_between_acceptance_and_completion():
    rows = [
        {
            "model": "bge",
            "pages": 1,
            "format": "txt",
            "path": "queued",
            "default": False,
            "ack_ms": t,
            "ready_ms": 100 - t,
            "parse_ms": 1,
            "chunks": 1,
        }
        for t in (9, 3, 7)
    ]
    assert median_rows(rows) == [{**rows[-1], "runs": 3}]
