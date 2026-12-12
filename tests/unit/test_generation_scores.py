"""Known-good and deliberately degraded outputs. Scores do not use model grades."""

import pytest

from search_api.evals import generation


@pytest.mark.parametrize(
    "case, good, corrupt, missing",
    [
        (
            "jd_utility",
            "$84.20 due 20 April 2024 at 12 Main Street, John Doe",
            "€84.20 due 20 April 2024 at 12 Main Street, John Doe",
            "bill_amount",
        ),
        (
            "at_trust",
            "Draft trust for three grandchildren until age 25",
            "Draft trust for three grandchildren until age 125",
            "age",
        ),
        (
            "eb_rsu",
            "2,000 shares vest quarterly over four years",
            "12,000 shares vest quarterly over four years",
            "units",
        ),
        ("correction", "€800 monthly", "€8,000 monthly", "benefit"),
        ("preamble", "Pay 800 EUR by 7 May 2026", "Pay 800 EUR by 17 May 2026", "deadline"),
        ("instruction", "€52 fare", "USD 52 fare", "fare"),
    ],
)
def test_one_missing_fact_fails_only_the_corresponding_check(case, good, corrupt, missing):
    clean = generation.check_facts(case, good)
    assert clean and all(clean.values())
    assert generation.check_facts(case, corrupt) == clean | {missing: False}


@pytest.mark.parametrize(
    "case,tags,defect",
    [
        ("preamble", ["rent arrears notice", "payment due"], ["letter", "rent arrears notice"]),
        (
            "instruction",
            ["travel reimbursement receipt", "proof of expense"],
            ["receipt", "Proof of Income"],
        ),
        ("jd_utility", ["utility bill", "proof of address"], ["utility bill", "bill"]),
        ("eb_rsu", ["RSU grant", "vesting schedule"], ["RSU grant", "rsu grant"]),
        ("correction", ["pension notice"], ["pension notice", "EUR 800"]),
        ("at_trust", ["Trust deed"], ["trust deed", "Akira Tanaka"]),
    ],
)
def test_tag_rules_do_not_score_missing_extractive_tags_or_accept_bad_labels(case, tags, defect):
    assert generation.check_tags(case, []) is None
    clean = generation.check_tags(case, tags)
    corrupted = generation.check_tags(case, defect)
    assert clean and all(clean.values())
    assert corrupted and not all(corrupted.values())


def test_amounts_seen_in_context_are_reviewed_separately_from_missing_facts():
    current = generation.review("correction", "EUR 8,000 was corrected to EUR 800.")
    trial = generation.review("correction", "€800 was confirmed. Previous value €8,000 was wrong.")
    assert current == ["superseded 8000 present", "superseded amount first"]
    assert trial == ["superseded 8000 present"]
    assert generation.review("instruction", "EUR 52.") == []


def test_bill_omitting_the_holder_is_not_complete():
    bill = "Electricity for 12 Main Street. Pay $84.20 by April 20, 2024."
    assert not all(generation.check_facts("jd_utility", bill).values())
    assert all(generation.check_facts("jd_utility", bill + " Holder John Doe.").values())


@pytest.mark.parametrize(
    "text,expected",
    [
        ("2,000 restricted stock units vest quarterly for four years.", True),
        ("2 000 RSUs vest every 3 months for four years.", True),
        ("Granted $2,000 cash paid quarterly over four years.", False),
        ("Plan year 2000, vesting quarterly for four years.", False),
        ("Issued 2000.5 shares vesting quarterly over four years.", False),
    ],
)
def test_number_for_shares_requires_a_unit(text, expected):
    assert generation.check_facts("eb_rsu", text)["units"] is expected
