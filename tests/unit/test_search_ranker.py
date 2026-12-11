"""Ranking (pure): client candidates → ordered, scored, explained hits."""

from datetime import UTC, datetime, timedelta

from search_api.domain.search import ClientCandidate, ClientField
from search_api.search.ranker import rank_clients
from tests.contracts.client_repository import make_client

T0 = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def candidate(*fields: ClientField, minutes: int = 0) -> ClientCandidate:
    created_at = T0 + timedelta(minutes=minutes)
    client = make_client(email=f"c{minutes}@example.com", created_at=created_at)
    return ClientCandidate(client=client, matched_fields=list(fields))


def test_a_hit_says_it_is_a_client_and_why_it_matched():
    match = candidate("email")

    [hit] = rank_clients("NevisWealth", [match])

    assert hit.type == "client"
    assert hit.client == match.client
    assert hit.matched_fields == ["email"]
    assert hit.matched_terms == ["NevisWealth"]
    assert 0 < hit.score <= 1


def test_name_or_email_matches_rank_above_description_only_matches():
    described = candidate("description", minutes=5)  # newer, so recency alone would put it first
    named = candidate("last_name", minutes=0)

    hits = rank_clients("Doe", [described, named])

    assert [hit.client for hit in hits] == [named.client, described.client]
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
