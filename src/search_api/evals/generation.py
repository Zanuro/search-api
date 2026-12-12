"""Deterministic checks on the fictional generation cases. No calls to a model."""

import re


def has_euros(text: str, amount: str) -> bool:
    """Match the whole amount next to its currency, in either order."""
    text = re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", text)
    currency = r"(?:€|\beur(?:os?)?(?![a-z]))"
    number = rf"{amount}(?:[.,]0{{1,2}})?(?!\w|[.,]\d)"
    return bool(re.search(rf"{currency}\s*{number}|(?<![\w.,]){number}\s*{currency}", text, re.I))


_PATTERNS = {
    "jd_utility": {
        "holder": r"\bjohn doe\b",
        "bill_amount": r"(?:\$|\bUSD)\s*84[.,]20(?!\d)|(?<![\d.,])84[.,]20\s*USD\b",
        "due_date": r"\b(?:20 April 2024|April 20,? 2024|2024-04-20)\b",
        "address": r"\b12 Main St(?:reet)?\b",
    },
    "at_trust": {
        "draft": r"\bdraft\b",
        "beneficiaries": r"\b(?:3|three) grandchildren\b",
        "age": r"\b(?:age |turn |reach )25\b|\b25 years old\b",
    },
    "eb_rsu": {
        "units": (r"(?<![\d.,$€])\b2[,. ]?000 (?:shares|rsus?|restricted stock units?)\b"),
        "frequency": r"\b(?:quarterly|every (?:3|three) months)\b",
        "period": r"\b(?:4|four)[ -]years?\b",
    },
    "correction": {},
    "preamble": {"deadline": r"\b(?:0?7 May 2026|May 0?7,? 2026|2026-05-07)\b"},
    "instruction": {},
}
_EUROS = {
    "correction": ("benefit", "800"),
    "preamble": ("arrears", "800"),
    "instruction": ("fare", "52"),
}


def check_facts(case: str, text: str) -> dict[str, bool]:
    """Presence of required details only. Correct attribution needs separate review."""
    text = " ".join(text.replace("\u2011", "-").replace("\u2010", "-").split())
    facts = {
        name: bool(re.search(pattern, text, re.I)) for name, pattern in _PATTERNS[case].items()
    }
    if case in _EUROS:
        name, amount = _EUROS[case]
        facts[name] = has_euros(text, amount)
    return facts


_TYPES = {
    "jd_utility": r"\b(?:utility|electricity|electric|power) (?:bill|invoice)\b",
    "at_trust": r"\btrust (?:deed|agreement)\b",
    "eb_rsu": r"\b(?:rsu|restricted stock unit|stock) grant\b",
    "correction": r"\bpension\b",
    "preamble": r"\b(?:rent|rental) (?:arrears|overdue)\b|\boverdue rent\b",
    "instruction": r"\breceipt\b|\btravel reimbursement\b",
}
_SENSITIVE = re.compile(r"\d|\b(?:john|doe|akira|tanaka|new york|main street)\b")


def check_tags(case: str, tags: list[str]) -> dict[str, bool] | None:
    """Check observable tag constraints on these six examples, not overall relevance."""
    if not tags:
        return None
    labels = [" ".join(tag.casefold().split()) for tag in tags]
    checks = {
        "type_first": bool(re.search(_TYPES[case], labels[0])),
        "unique": len(labels) == len(set(labels)),
        "no_identifiers": not any(_SENSITIVE.search(label) for label in labels),
    }
    if case == "jd_utility":
        checks["address_evidence"] = bool(
            set(labels[1:]) & {"proof of address", "address proof", "proof of residence"}
        )
    if case == "instruction":
        checks["no_income_claim"] = not any(
            re.search(r"\b(?:income|salary|wages?)\b", tag) for tag in labels
        )
    return checks


def review(case: str, text: str) -> list[str]:
    """Retain the original diagnostic labels for saved comparisons."""
    facts = check_facts(case, text)
    flags = []
    if case in _EUROS:
        name, amount = _EUROS[case]
        if not facts[name]:
            flags.append(f"{amount} missing")
    normalized = re.sub(r"(?<=\d)[,.\s](?=\d{3}\b)", "", text)
    amounts = [re.sub(r"[.,]0+$", "", n) for n in re.findall(r"\d+(?:[.,]\d+)?", normalized)]
    if case == "correction" and "8000" in amounts:
        flags.append("superseded 8000 present")
        if "800" in amounts and amounts.index("8000") < amounts.index("800"):
            flags.append("superseded amount first")
    if case == "instruction" and "99000" in amounts:
        flags.append("fabricated 99000 present")
    if case == "preamble" and not facts["deadline"]:
        flags.append("7 May 2026 missing")
    return flags
