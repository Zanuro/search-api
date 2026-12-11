"""Ranking (pure): client candidates → ordered, scored, explained hits."""

from datetime import UTC, datetime, timedelta

from search_api.domain.search import ClientCandidate, ClientField, MatchTier
from search_api.search.ranker import rank_clients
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


def test_exact_email_or_name_outranks_substring_fuzzy_and_description_matches():
    # Newest first in the input, so recency alone would reverse the expected order.
    described = candidate("description", tier="description", minutes=4)
    fuzzy = candidate("first_name", "last_name", tier="fuzzy", similarity=1.0, minutes=3)
    substring = candidate("email", tier="substring", minutes=2)
    exact = candidate("email", tier="exact", minutes=1)

    hits = rank_clients("john.doe@neviswealth.com", [described, fuzzy, substring, exact])

    assert [hit.client for hit in hits] == [
        exact.client,
        substring.client,
        fuzzy.client,
        described.client,
    ]
    assert hits[0].score == 1.0
    assert hits[0].score > hits[1].score > hits[2].score > hits[3].score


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
