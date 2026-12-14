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

CONCEPT_MAP_VERSION = "2026-12-14.1"


@dataclass(frozen=True)
class Concept:
    name: str
    triggers: tuple[str, ...]  # purpose phrases an advisor types
    evidence: tuple[str, ...]  # what documents serving that purpose are called


# A pay stub can prove income. An income tax return is not a pay stub.
_WAGE_RECORDS = (
    "payslip",
    "pay slip",
    "salary slip",
    "payroll slip",
    "remuneration slip",
    "pay stub",
    "paystub",
)

CONCEPTS: tuple[Concept, ...] = (
    Concept(
        name="proof of address",
        triggers=(
            "proof of address",
            "address proof",
            "proof of residence",
            "residence proof",
            "proof of residency",
            "proof of domicile",
            "evidence of residence",
            "evidence of residency",
            "residence verification",
            "verification of residence",
            "verification of residency",
            "address verification",
            "verification of address",
            "evidence of address",
            "address evidence",
            "residential address proof",
            "proof of residential address",
            "proof of home address",
            "proof of where i live",
            "evidence of where i live",
            "residency verification",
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
            "residential lease",
            "residential rental agreement",
            "apartment lease",
        ),
    ),
    Concept(
        name="proof of identity",
        triggers=(
            "proof of identity",
            "identity proof",
            "identity document",
            "identity documents",
            "identification documents",
            "identification document",
            "proof of id",
            "id document",
            "photo id",
            "photo identification",
            "id",
            "identification",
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
            *_WAGE_RECORDS,
            "tax return",
            "pension statement",
            "employment contract",
        ),
    ),
    Concept(
        name="salary records",
        triggers=(
            "pay slip",
            "pay slips",
            "payslip",
            "payslips",
            "salary slip",
            "salary slips",
            "payroll slip",
            "payroll slips",
            "remuneration slip",
            "remuneration slips",
            "pay stub",
            "pay stubs",
            "paystub",
            "paystubs",
            "pay details",
            "proof of salary",
            "salary evidence",
        ),
        evidence=_WAGE_RECORDS,
    ),
    Concept(
        name="pension statements",
        triggers=(
            "pension statement",
            "pension statements",
            "pension benefit statement",
            "pension benefit statements",
            "retirement benefit statement",
            "retirement benefit statements",
        ),
        evidence=("pension statement", "pension benefit statement", "retirement benefit statement"),
    ),
    Concept(
        name="tax filing",
        triggers=("tax filing", "tax filings", "tax declaration", "tax declarations"),
        evidence=("tax return", "tax declaration", "tax filing"),
    ),
    Concept(
        name="inheritance records",
        triggers=(
            "inheritance",
            "inheritance papers",
            "proving inheritance",
            "proof of inheritance",
            "inheritance evidence",
            "evidence of inheritance",
            "probate papers",
            "probate documents",
        ),
        evidence=("grant of probate", "inheritance certificate", "certificate of inheritance"),
    ),
    Concept(
        name="source of wealth",
        triggers=(
            "source of wealth",
            "proof of wealth",
            "wealth evidence",
            "wealth verification",
            "source of funds",
            "origin of wealth",
            "origin of funds",
            "evidence of wealth",
            "wealth source",
        ),
        evidence=(
            "certificate of inheritance",
            "inheritance certificate",
            "grant of probate",
            "inheritance proceeds",
            "sale agreement",
            "sale proceeds",
            "gift letter",
            "share sale",
        ),
    ),
    Concept(
        name="proof of employment",
        triggers=(
            "proof of employment",
            "employment proof",
            "evidence of employment",
            "employment verification",
            "verification of employment",
            "employment documents",
        ),
        evidence=(
            "payslip",
            "pay slip",
            "salary slip",
            "employment contract",
            "employment letter",
            "employment certificate",
            "contract of employment",
        ),
    ),
    Concept(
        name="property records",
        triggers=(
            "property documents",
            "property records",
            "property paperwork",
            "real estate documents",
            "real estate records",
            "real estate paperwork",
        ),
        evidence=(
            "title deed",
            "land registry",
            "property deed",
            "mortgage statement",
            "property sale",
            "sale of land",
            "sale of property",
            "land transfer",
            "tenancy agreement",
            "lease agreement",
            "rental agreement",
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
        name="tenancy",
        triggers=("lease", "rental contract", "rent agreement", "tenancy contract"),
        evidence=("tenancy agreement", "rental agreement", "lease agreement"),
    ),
    Concept(
        # US spellings of the licence this corpus spells the UK way.
        name="driving licence",
        triggers=("driving license", "drivers license", "driver license", "drivers licence"),
        evidence=("driving licence", "driver's licence"),
    ),
    Concept(
        name="politically exposed person",
        triggers=("pep", "pep check", "pep status"),
        evidence=("politically exposed", "kyc questionnaire"),
    ),
    Concept(
        name="share disposals",
        triggers=("selling shares", "selling stock", "share disposal", "sale of shares"),
        evidence=("share sale", "stock sale", "sale of shares", "share disposal"),
    ),
    Concept(
        name="equity compensation",
        triggers=(
            "employee stock options",
            "employee share options",
            "stock options",
            "share options",
            "ipo",
            "equity compensation",
        ),
        evidence=(
            "restricted stock",
            "stock unit",
            "rsu",
            "grant letter",
            "initial public offering",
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
_TRIGGERS = frozenset(trigger for concept in CONCEPTS for trigger in concept.triggers)
# A purpose phrase that is also evidence (`risk tolerance`) still triggers; the rest name evidence.
_EVIDENCE_ONLY = tuple(
    phrase.split() for concept in CONCEPTS for phrase in concept.evidence if phrase not in _TRIGGERS
)

# Words that say *a document* rather than narrow the purpose (`ID docs`, `copy of the lease`),
# plus the stop words around them. They are left out of the context every expansion requires.
FILLER_WORDS = frozenset(
    {
        "document",
        "documents",
        "doc",
        "docs",
        "file",
        "files",
        "copy",
        "copies",
        "scan",
        "scans",
        "paperwork",
        "client",
        "clients",
        "for",
        "the",
        "a",
        "of",
    }
)


def expand(query: str) -> list[QueryExpansion]:
    """The evidence phrases of every purpose phrase in the query, in map order, each once.

    A purpose matches as whole words in order, ignoring letter case, accents and punctuation
    (`Address-Proof.` is `address proof`). The query words outside the purposes stay required as
    the context of every expansion (`John address proof` → `utility bill` with `John`), except
    FILLER_WORDS (`ID docs` requires nothing). An evidence phrase equal to a matched purpose is
    left out: the query already matches it. Words that already name evidence never start a
    purpose (`id card`, `lease agreement` stay precise).
    """
    words = list(_WORD.finditer(query))
    folded = [fold(word[0]) for word in words]
    matched: list[Concept] = []
    used_triggers: set[str] = set()
    covered: set[int] = set()  # indexes into `words` that belong to a matched purpose
    evidence = _positions(_EVIDENCE_ONLY, folded)
    for concept in CONCEPTS:
        for trigger in concept.triggers:
            for start in _occurrences(trigger.split(), folded):
                if evidence & set(range(start, start + len(trigger.split()))):
                    continue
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
    result = [QueryExpansion(phrase=phrase, context=context) for phrase in phrases]
    # A share sale alone is not property evidence. Require a real-estate term too.
    if any(c.name == "property records" for c in matched) and "sale agreement" not in phrases:
        result.extend(
            QueryExpansion(phrase=term, context=f"{context} sale agreement".strip())
            for term in ("land", "plot", "property", "house", "apartment")
        )
    return result


def _occurrences(trigger: list[str], words: list[str]) -> list[int]:
    width = len(trigger)
    return [i for i in range(len(words) - width + 1) if words[i : i + width] == trigger]


def _positions(phrases: tuple[list[str], ...], words: list[str]) -> set[int]:
    """Indexes into `words` covered by any occurrence of any of `phrases`."""
    return {
        i
        for phrase in phrases
        for start in _occurrences(phrase, words)
        for i in range(start, start + len(phrase))
    }


def _context(query: str, purpose_words: list[re.Match[str]]) -> str:
    """The query with the purpose words blanked out; what is left without a letter or digit
    (`-` of `address-proof`) or only FILLER_WORDS (`docs.`) is dropped, the rest kept as typed
    (`john.doe@x.com`)."""
    text = list(query)
    for word in purpose_words:
        text[word.start() : word.end()] = " " * (word.end() - word.start())
    return " ".join(token for token in "".join(text).split() if not _is_filler(token))


def _is_filler(token: str) -> bool:
    return all(fold(word) in FILLER_WORDS for word in _WORD.findall(token))
