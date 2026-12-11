"""Concept-map query expansion (D-005): what a document is *for* → the documents that prove it."""

import re

import pytest

from search_api.search.concept_map import CONCEPT_MAP_VERSION, CONCEPTS, expand
from search_api.search.normalizer import fold


def phrases(query: str) -> list[str]:
    return [expansion.phrase for expansion in expand(query)]


def test_brief_example_address_proof_expands_to_the_utility_bill():
    found = phrases("address proof")

    assert {"utility bill", "bank statement", "tenancy agreement"} <= set(found)
    assert all(expansion.context == "" for expansion in expand("address proof"))


@pytest.mark.parametrize(
    ("query", "evidence"),
    [
        ("proof of address", "utility bill"),
        ("proof of residence", "bank statement"),
        ("identity document", "passport"),
        ("proof of identity", "driving licence"),
        ("proof of income", "payslip"),
        ("income verification", "tax return"),
        ("source of wealth", "certificate of inheritance"),
        ("source of funds", "sale agreement"),
        ("risk appetite", "risk tolerance"),
        ("attitude to risk", "suitability assessment"),
        ("estate planning", "trust deed"),
        ("succession planning", "inheritance tax"),
    ],
)
def test_each_concept_group_expands_its_purpose_to_its_evidence(query, evidence):
    assert evidence in phrases(query)


@pytest.mark.parametrize(
    "query",
    [
        "cap table",
        "quantum chromodynamics",
        "NevisWealth",
        "Rossi",
        # One word of a purpose phrase is not the purpose.
        "proof",
        "address",
        "residence",
        "income",
        "wealth",
        "risk",
    ],
)
def test_unrelated_queries_are_not_expanded(query):
    assert expand(query) == []


@pytest.mark.parametrize(
    "evidence",
    sorted(
        {phrase for concept in CONCEPTS for phrase in concept.evidence}
        - {trigger for concept in CONCEPTS for trigger in concept.triggers}
    ),
)
def test_expansion_is_directional_evidence_never_expands_back(evidence):
    # `utility bill` does not mean "every proof of address": that would drown a precise query.
    assert expand(evidence) == []


@pytest.mark.parametrize(
    "query",
    [
        "addressproof",  # words run together
        "proof of addresses",  # a different word, not the phrase
        "address proofs",
        "proof address",  # words of the phrase, not the phrase
        "address the proof",
    ],
)
def test_triggers_match_whole_words_in_order(query):
    assert expand(query) == []


@pytest.mark.parametrize(
    "query", ["ADDRESS PROOF", "Address  Proof", "address-proof", "ádDress pröof", "address proof."]
)
def test_letter_case_accents_whitespace_and_punctuation_are_ignored(query):
    assert "utility bill" in phrases(query)


def test_query_words_outside_the_purpose_stay_required_as_context():
    found = expand("John Doe address proof 2024")

    assert "utility bill" in [expansion.phrase for expansion in found]
    assert {expansion.context for expansion in found} == {"John Doe 2024"}


def test_context_keeps_the_words_as_typed():
    [context] = {expansion.context for expansion in expand("proof of address john.doe@x.com")}

    assert context == "john.doe@x.com"


def test_two_purposes_in_one_query_expand_both():
    found = expand("proof of identity and proof of address")

    assert {"passport", "utility bill"} <= {expansion.phrase for expansion in found}
    assert {expansion.context for expansion in found} == {"and"}


def test_a_trigger_is_not_repeated_as_its_own_expansion():
    # `risk tolerance` is a purpose and evidence of a risk profile; the query already matches it.
    found = phrases("risk tolerance")

    assert "risk tolerance" not in found
    assert "suitability assessment" in found


def test_each_evidence_phrase_is_listed_once_per_query():
    found = phrases("proof of address and proof of income")

    assert len(found) == len(set(found))


def test_the_map_is_versioned_and_written_folded():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}\.\d+", CONCEPT_MAP_VERSION)  # date.revision
    for concept in CONCEPTS:
        assert concept.triggers and concept.evidence, concept.name
        for phrase in (*concept.triggers, *concept.evidence):
            assert phrase == " ".join(fold(phrase).split()), phrase


def test_a_purpose_phrase_belongs_to_one_concept():
    triggers = [trigger for concept in CONCEPTS for trigger in concept.triggers]

    assert len(triggers) == len(set(triggers))
