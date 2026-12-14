"""Ranking (pure): client and document candidates → one ordered, scored, explained list."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from search_api.domain.search import (
    LIMIT_DEFAULT,
    ClientCandidate,
    ClientField,
    DocumentCandidate,
    DocumentField,
    DocumentSummary,
    MatchTier,
)
from search_api.search.ranker import DOCUMENT_CEILING, merge, rank_clients, rank_documents
from tests.contracts.client_repository import make_client

T0 = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def candidate(
    *fields: ClientField, tier: MatchTier = "substring", similarity: float = 0.0, minutes: int = 0
) -> ClientCandidate:
    created_at = T0 + timedelta(minutes=minutes)
    client = make_client(email=f"c{minutes}@example.com", created_at=created_at)
    return ClientCandidate(
        client=client, matched_fields=list(fields), tier=tier, similarity=similarity
    )


def test_a_hit_says_it_is_a_client_and_why_it_matched():
    match = candidate("email")

    [hit] = rank_clients("NevisWealth", [match])

    assert hit.type == "client"
    assert hit.client == match.client
    assert hit.matched_fields == ["email"]
    assert hit.matched_terms == ["NevisWealth"]
    assert 0 < hit.score <= 1


def test_exact_first_name_outranks_substring_fuzzy_and_description_matches():
    # Newest first in the input, so recency alone would reverse the expected order.
    described = candidate("description", tier="description", minutes=4)
    fuzzy = candidate("first_name", "last_name", tier="fuzzy", similarity=1.0, minutes=3)
    substring = candidate("email", tier="substring", minutes=2)
    exact = candidate("first_name", tier="exact", minutes=1)

    hits = rank_clients("John", [described, fuzzy, substring, exact])

    assert [hit.client for hit in hits] == [
        exact.client,
        substring.client,
        fuzzy.client,
        described.client,
    ]
    assert hits[0].score == 1.0
    assert hits[0].score > hits[1].score > hits[2].score > hits[3].score


def test_exact_lookup_keeps_namesakes_and_description_evidence_but_skips_typo_only_hits():
    exact = candidate("first_name", "last_name", tier="exact")
    namesake = candidate("first_name", "last_name", tier="exact", minutes=1)
    similar = candidate("last_name", tier="fuzzy", minutes=2)
    described = candidate("last_name", "description", tier="fuzzy", minutes=3)

    hits = rank_clients("John Doe", [similar, described, exact, namesake])

    assert [h.client for h in hits] == [namesake.client, exact.client, described.client]


def test_a_closer_typo_ranks_higher_within_the_fuzzy_tier():
    close = candidate("first_name", "last_name", tier="fuzzy", similarity=0.55, minutes=0)
    far = candidate("first_name", "last_name", tier="fuzzy", similarity=0.42, minutes=1)

    hits = rank_clients("Jon Doe", [far, close])

    assert [hit.client for hit in hits] == [close.client, far.client]


def test_the_weakest_fuzzy_match_still_outranks_a_description_only_match():
    weak_typo = candidate("last_name", tier="fuzzy", similarity=0.0)
    described = candidate("description", tier="description", minutes=1)

    hits = rank_clients("dough", [described, weak_typo])

    assert hits[0].client == weak_typo.client
    assert hits[0].score > hits[1].score


def test_equal_scores_put_the_newest_client_first():
    older, newer = candidate("email", minutes=0), candidate("email", minutes=1)

    hits = rank_clients("example", [older, newer])

    assert [hit.client for hit in hits] == [newer.client, older.client]


def test_more_matched_fields_do_not_change_the_tier():
    # A name hit is a name hit; also matching the description must not outrank an email hit.
    name_and_description = candidate("first_name", "description", minutes=0)
    email_only = candidate("email", minutes=1)

    hits = rank_clients("john", [name_and_description, email_only])

    assert hits[0].score == hits[1].score
    assert hits[0].client == email_only.client


def test_matched_fields_are_listed_in_a_stable_order():
    [hit] = rank_clients("doe", [candidate("description", "email", "last_name")])

    assert hit.matched_fields == ["last_name", "email", "description"]


def test_results_are_capped_at_the_limit():
    many = [candidate("email", minutes=minute) for minute in range(5)]

    hits = rank_clients("example", many, limit=3)

    assert [hit.client for hit in hits] == [c.client for c in reversed(many)][:3]


def test_no_candidates_give_no_hits():
    assert rank_clients("anything", []) == []


# --- documents and the cross-type merge (D-011) ---------------------------------------------


def document_candidate(
    *fields: DocumentField,
    rank: float = 0.5,
    minutes: int = 0,
    title: str = "Cap table",
    terms: tuple[str, ...] = ("cap table",),
) -> DocumentCandidate:
    summary = DocumentSummary(
        owner_name="Noah Wealthy",
        id=uuid4(),
        client_id=uuid4(),
        title=title,
        content_preview="Capitalization table of a seed-stage startup.",
        summary="Capitalization table.",
        created_at=T0 + timedelta(minutes=minutes),
    )
    return DocumentCandidate(
        document=summary,
        matched_fields=list(fields) or ["title"],
        matched_terms=list(terms),
        rank=rank,
        highlight="<mark>Cap</mark> <mark>table</mark>",
    )


def test_a_document_hit_says_it_is_a_document_why_it_matched_and_where():
    match = document_candidate("tags", "content", "title")

    [hit] = rank_documents([match])

    assert hit.type == "document"
    assert hit.document == match.document
    assert hit.matched_fields == ["title", "content", "tags"]
    assert hit.matched_terms == ["cap table"]
    assert hit.highlight == match.highlight


def test_a_document_hit_reports_the_concept_map_expansions_that_matched():
    # `address proof` matched only through the concept map (D-005).
    match = document_candidate("content", terms=("utility bill", "electricity bill"))

    [hit] = rank_documents([match])

    assert hit.matched_terms == ["utility bill", "electricity bill"]


def test_single_channel_scores_are_normalised_to_the_description_tier():
    best = document_candidate(rank=0.6)
    half = document_candidate(rank=0.3, minutes=1)

    hits = rank_documents([half, best])

    assert [hit.document for hit in hits] == [best.document, half.document]
    assert [hit.score for hit in hits] == pytest.approx([0.4, 0.4 * 61 / 62])


def test_documents_with_equal_rank_put_the_newest_first():
    older, newer = document_candidate(minutes=0), document_candidate(minutes=1)

    hits = rank_documents([older, newer])

    assert [hit.document for hit in hits] == [newer.document, older.document]
    assert hits[0].score == hits[1].score == 0.4


def test_documents_ranked_zero_by_the_channel_still_score_as_matches():
    [hit] = rank_documents([document_candidate(rank=0.0)])

    assert hit.score == 0.4


def test_one_channel_alone_does_not_bury_a_description_hit():
    description_only = rank_clients("vineyard", [candidate("description", tier="description")])
    [document] = rank_documents([document_candidate(rank=0.2)])

    hits = merge(description_only, [document], limit=LIMIT_DEFAULT)

    assert [hit.type for hit in hits] == ["client", "document"]


def test_merge_puts_clients_before_documents_on_equal_scores():
    # The document is newer, so recency alone would put it first.
    described = rank_clients("vineyard", [candidate("description", tier="description")])
    [document] = rank_documents([document_candidate(rank=0.8, minutes=5)])

    hits = merge(described, [document], limit=LIMIT_DEFAULT)

    assert [hit.type for hit in hits] == ["client", "document"]
    assert hits[0].score == hits[1].score == 0.4


@pytest.mark.parametrize("tier", ["exact", "substring"])
def test_an_identifier_match_outranks_a_document_both_channels_agree_on(tier: MatchTier):
    # `NevisWealth`: John's email vs a memo titled "NevisWealth onboarding memo" (audit N1).
    [client] = rank_clients("NevisWealth", [candidate("email", tier=tier, minutes=0)])
    memo = document_candidate(rank=0.9, minutes=5, title="NevisWealth onboarding memo")
    [document] = rank_documents([memo], [memo])

    hits = merge([client], [document], limit=LIMIT_DEFAULT)

    assert [hit.type for hit in hits] == ["client", "document"]
    assert hits[0].score > hits[1].score


def test_merge_puts_the_newest_first_among_equal_scores_of_one_type():
    documents = rank_documents([document_candidate(minutes=1), document_candidate(minutes=3)])
    clients = rank_clients("x", [candidate("email", tier="exact", minutes=m) for m in (2, 4)])

    hits = merge(clients, documents, limit=LIMIT_DEFAULT)

    created = [hit.created_at for hit in hits]
    assert [hit.type for hit in hits] == ["client", "client", "document", "document"]
    assert created == sorted(created[:2], reverse=True) + sorted(created[2:], reverse=True)


def test_merge_caps_the_combined_list_at_the_limit():
    clients = rank_clients("x", [candidate("email", tier="exact", minutes=m) for m in range(3)])
    documents = rank_documents([document_candidate(minutes=m) for m in range(3)])

    hits = merge(clients, documents, limit=4)

    assert [hit.type for hit in hits] == ["client", "client", "client", "document"]


def test_merge_of_nothing_is_empty():
    assert merge([], [], limit=LIMIT_DEFAULT) == []


def test_rrf_rewards_agreement_and_preserves_lexical_evidence():
    first = document_candidate(rank=0.8)
    both = document_candidate(rank=0.4)
    paraphrase = both.model_copy(update={"rank": 0.9, "matched_terms": []})
    semantic_only = document_candidate(rank=0.8, terms=())
    hits = rank_documents([first, both], [paraphrase, semantic_only])
    assert [h.document for h in hits] == [both.document, first.document, semantic_only.document]
    assert hits[0].matched_terms == ["cap table"]
    best = 1 / 62 + 1 / 61
    relative = [1.0, (1 / 61) / best, (1 / 62) / best]
    assert [h.score for h in hits] == pytest.approx([DOCUMENT_CEILING * r for r in relative])


def test_semantic_floor_excludes_weak_matches_without_removing_lexical_hits():
    weak = document_candidate(rank=0.669)
    strong = document_candidate(rank=0.67)
    assert rank_documents([], [weak]) == []
    assert [h.document for h in rank_documents([], [weak, strong])] == [strong.document]
    assert [h.document for h in rank_documents([weak])] == [weak.document]


def test_weak_semantic_only_hits_do_not_compete_with_direct_evidence():
    bill = document_candidate(rank=0.1, terms=("water bill",))
    permit = document_candidate(rank=0.736, terms=())
    invoice = document_candidate(rank=0.75, terms=())

    hits = rank_documents([bill], [permit, invoice])
    assert {h.document.id for h in hits} == {bill.document.id, invoice.document.id}
    assert [h.document for h in rank_documents([], [permit])] == [permit.document]


def test_moderate_similarity_still_corroborates_a_keyword_match():
    first = document_candidate(rank=0.9)
    bill = document_candidate(rank=0.5)
    passage = bill.model_copy(update={"rank": 0.67, "matched_terms": []})

    hits = rank_documents([first, bill], [passage])
    assert hits[0].document == bill.document
    assert hits[0].score == DOCUMENT_CEILING
