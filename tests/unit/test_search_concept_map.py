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


@pytest.mark.parametrize(
    ("query", "evidence"),
    [
        ("ID", "passport"),
        ("identification", "driving licence"),
        ("evidence of address", "utility bill"),
        ("address evidence", "bank statement"),
        ("lease", "tenancy agreement"),
        ("rental contract", "lease agreement"),
        ("driving license", "driving licence"),
        ("drivers license", "driver's licence"),
        ("PEP", "politically exposed"),
        ("IPO", "initial public offering"),
        ("stock options", "restricted stock"),
        ("share options", "grant letter"),
        ("wealth source", "certificate of inheritance"),
    ],
)
def test_abbreviations_us_spellings_and_synonyms_expand(query, evidence):
    assert evidence in phrases(query)


@pytest.mark.parametrize(
    ("query", "context"),
    [
        ("proof of address documents", ""),
        ("proof of identity docs", ""),
        ("Proof of address: Docs.", ""),
        ("copy of the lease", ""),
        ("IPO paperwork", ""),
        ("client ID scan", ""),
        ("ID copy for Maria", "Maria"),
        ("wealth source documents Rossi", "Rossi"),
    ],
)
def test_words_naming_a_document_do_not_narrow_the_purpose(query, context):
    # `docs` is what every result is; requiring it would leave `proof of identity docs` empty.
    assert {expansion.context for expansion in expand(query)} == {context}


@pytest.mark.parametrize(
    "query",
    ["id card", "Maria id card", "national id", "lease agreement", "lease agreement Dublin"],
)
def test_a_query_naming_the_evidence_stays_precise_even_around_a_short_trigger(query):
    # `id` and `lease` are purposes alone, but inside `id card` / `lease agreement` they name it.
    assert expand(query) == []


def test_a_filler_word_alone_is_not_a_purpose():
    assert expand("documents") == []


@pytest.mark.parametrize(
    ("purpose", "evidence"),
    [
        ("proof of employment", "payslip"),
        ("employment verification", "employment contract"),
        ("proof of wealth", "certificate of inheritance"),
        ("property documents", "tenancy agreement"),
        ("real estate records", "title deed"),
        ("identity documents", "passport"),
        ("employee stock options", "rsu"),
    ],
)
def test_additional_evidence_keeps_unrelated_context(purpose, evidence):
    assert (evidence, "2024") in [(e.phrase, e.context) for e in expand(purpose + " 2024")]


def test_property_sale_evidence_has_no_repeated_match_labels():
    evidence = expand("property documents")
    assert len({e.phrase for e in evidence}) == len(evidence)


def test_wealth_requires_evidence_beyond_a_mention_of_inheritance_tax():
    evidence = phrases("proof of wealth")
    assert "inheritance" not in evidence
    assert "inheritance certificate" in evidence


@pytest.mark.parametrize("query", ["residential address proof", "evidence of where I live"])
def test_home_evidence_includes_household_bills_without_generic_business_leases(query):
    found = expand(query)
    assert {"utility bill", "bank statement", "residential lease"} <= {e.phrase for e in found}
    assert all(not e.context for e in found)
    assert "lease agreement" not in phrases(query)
    assert "lease agreement" in phrases("property records")


@pytest.mark.parametrize("query", ["pay slip", "payroll slips", "pay details", "proof of salary"])
def test_wage_queries_keep_period_and_do_not_expand_to_pension_or_tax_records(query):
    found = expand(f"{query} for April 2025")
    assert "payslip" in {e.phrase for e in found}
    assert all(e.context == "April 2025" for e in found)
    assert not {"pension statement", "tax return"} & {e.phrase for e in found}
    assert not expand("payroll software")


@pytest.mark.parametrize(
    ("purpose", "evidence"),
    [
        ("tax filing", "tax return"),
        ("tax filings", "tax return"),
        ("photo identification", "driving licence"),
        ("probate papers", "grant of probate"),
        ("inheritance", "inheritance certificate"),
    ],
)
def test_specific_purposes_do_not_require_their_own_words_in_the_source(purpose, evidence):
    assert (evidence, "") in [(e.phrase, e.context) for e in expand(purpose)]
    assert expand("inheritance tax") == []
    assert expand("tax filing software")[0].context == "software"


def test_stock_sale_phrases_keep_proceeds_as_required_evidence():
    found = expand("proceeds from selling shares")
    assert ("share sale", "proceeds from") in [(e.phrase, e.context) for e in found]
    assert "restricted stock" not in phrases("selling shares")
    assert not expand("selling a house")


def test_remuneration_slips_find_wage_records_for_the_requested_period():
    found = expand("remuneration slips for July 2025")
    assert {"payslip", "pay slip", "salary slip"} <= {e.phrase for e in found}
    assert {e.context for e in found} == {"July 2025"}
    assert "remuneration slip" in phrases("pay stubs")
    assert expand("remuneration policy") == []


@pytest.mark.parametrize(
    "purpose", ["proving inheritance", "proof of inheritance", "inheritance evidence"]
)
def test_proof_of_inheritance_uses_probate_and_preserves_the_owner(purpose):
    found = expand(f"Ada Brooks documents {purpose}")
    assert ("grant of probate", "Ada Brooks") in [(e.phrase, e.context) for e in found]
    assert expand("inheritance tax") == []


def test_dated_pension_statements_require_statement_evidence_for_that_year():
    found = expand("pension statement for 2025")
    assert {"pension benefit statement", "retirement benefit statement"} <= {
        e.phrase for e in found
    }
    assert {e.context for e in found} == {"2025"}
    assert "pension statement" in phrases("pension benefit statements")
    assert not expand("retirement contribution")


@pytest.mark.parametrize(
    "query",
    [
        "proof of domicile",
        "evidence of residence",
        "evidence of residency",
        "verification of residence",
        "verification of residency",
        "residence verification",
    ],
)
def test_residence_checks_find_bills_and_keep_the_requested_year(query):
    assert ("utility bill", "2025") in [(e.phrase, e.context) for e in expand(f"{query} 2025")]
    assert "utility bill" not in phrases("residence permit")


def test_income_evidence_includes_wage_records_but_the_reverse_stays_specific():
    income = expand("proof of income 2025")
    assert {"pay stub", "paystub", "payroll slip", "remuneration slip"} <= {
        e.phrase for e in income
    }
    assert {e.context for e in income} == {"2025"}
    assert not {"tax return", "pension statement", "employment contract"} & set(phrases("pay stub"))
