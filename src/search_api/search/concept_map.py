"""Curated wealth/KYC concept map (pure data + expansion, D-005).

An advisor often searches for what a document is *for* (`address proof`), while the document says
what it *is* (`utility bill`). Each concept lists purpose phrases (triggers) and the evidence
documents that serve that purpose. Expansion is directional: a purpose expands to its evidence,
never the other way, so a precise query (`utility bill`) stays precise.

Phrases are English, lower case, without accents, and avoid stop words such as `will` (Postgres
drops them from a phrase). Review a change to the map like code, bump CONCEPT_MAP_VERSION and run
`make eval`.
"""

import re
from dataclasses import dataclass

from search_api.domain.search import QueryExpansion
from search_api.search.normalizer import fold

CONCEPT_MAP_VERSION = "2026-12-12.1"


@dataclass(frozen=True)
class Concept:
    name: str
    triggers: tuple[str, ...]  # purpose phrases an advisor types
    evidence: tuple[str, ...]  # what documents serving that purpose are called


CONCEPTS: tuple[Concept, ...] = (
    Concept(
        name="proof of address",
        triggers=(
            "proof of address",
            "address proof",
            "proof of residence",
            "residence proof",
            "proof of residency",
            "address verification",
            "verification of address",
        ),
        evidence=(
            "utility bill",
            "electricity bill",
            "gas bill",
            "water bill",
            "gas invoice",
            "council tax bill",
            "bank statement",
            "mortgage statement",
            "tenancy agreement",
            "lease agreement",
            "rental agreement",
        ),
    ),
    Concept(
        name="proof of identity",
        triggers=(
            "proof of identity",
            "identity proof",
            "identity document",
            "identification document",
            "proof of id",
            "id document",
            "photo id",
        ),
        evidence=(
            "passport",
            "driving licence",
            "driver's licence",
            "driver's license",
            "identity card",
            "id card",
            "national id",
            "residence permit",
        ),
    ),
    Concept(
        name="proof of income",
        triggers=(
            "proof of income",
            "income proof",
            "evidence of income",
            "income verification",
            "verification of income",
            "proof of earnings",
        ),
        evidence=(
            "payslip",
            "pay slip",
            "salary slip",
            "tax return",
            "pension statement",
            "employment contract",
        ),
    ),
    Concept(
        name="source of wealth",
        triggers=(
            "source of wealth",
            "source of funds",
            "origin of wealth",
            "origin of funds",
            "evidence of wealth",
        ),
        evidence=(
            "certificate of inheritance",
            "inheritance",
            "sale agreement",
            "sale proceeds",
            "gift letter",
            "share sale",
        ),
    ),
    Concept(
        name="risk profile",
        triggers=(
            "risk profile",
            "risk appetite",
            "risk tolerance",
            "attitude to risk",
            "risk assessment",
        ),
        evidence=(
            "risk tolerance",
            "risk profile",
            "suitability assessment",
            "kyc questionnaire",
            "know your customer questionnaire",
        ),
    ),
    Concept(
        name="estate planning",
        triggers=("estate planning", "succession planning", "inheritance planning"),
        evidence=(
            "trust deed",
            "family trust",
            "inheritance tax",
            "letter of wishes",
            "power of attorney",
        ),
    ),
)

_WORD = re.compile(r"[^\W_]+")


def expand(query: str) -> list[QueryExpansion]:
    """The evidence phrases of every purpose phrase in the query, in map order, each once.

    A purpose matches as whole words in order, ignoring letter case, accents and punctuation
    (`Address-Proof.` is `address proof`). The query words outside the purposes stay required as
    the context of every expansion (`John address proof` → `utility bill` with `John`). An
    evidence phrase equal to a matched purpose is left out: the query already matches it.
    """
    words = list(_WORD.finditer(query))
    folded = [fold(word[0]) for word in words]
    matched: list[Concept] = []
    used_triggers: set[str] = set()
    covered: set[int] = set()  # indexes into `words` that belong to a matched purpose
    for concept in CONCEPTS:
        for trigger in concept.triggers:
            for start in _occurrences(trigger.split(), folded):
                covered.update(range(start, start + len(trigger.split())))
                used_triggers.add(trigger)
                if concept not in matched:
                    matched.append(concept)
    if not matched:
        return []
    context = _context(query, [w for i, w in enumerate(words) if i in covered])
    phrases = dict.fromkeys(
        phrase for concept in matched for phrase in concept.evidence if phrase not in used_triggers
    )
    return [QueryExpansion(phrase=phrase, context=context) for phrase in phrases]


def _occurrences(trigger: list[str], words: list[str]) -> list[int]:
    width = len(trigger)
    return [i for i in range(len(words) - width + 1) if words[i : i + width] == trigger]


def _context(query: str, purpose_words: list[re.Match[str]]) -> str:
    """The query with the purpose words blanked out; what is left without a letter or digit
    (`-` of `address-proof`) is dropped, the rest kept as typed (`john.doe@x.com`)."""
    text = list(query)
    for word in purpose_words:
        text[word.start() : word.end()] = " " * (word.end() - word.start())
    return " ".join(token for token in "".join(text).split() if _WORD.search(token))
