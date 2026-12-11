from decimal import Decimal

import pytest

from app.accounting.corporate_actions import (
    Disposition,
    SplitTerms,
    disposition_for,
    settled,
    split_terms,
)

D = Disposition
DATE = "2020-03-02"
FOUR_FOR_ONE = split_terms(DATE, Decimal(1), Decimal(4))


@pytest.mark.parametrize(
    ("old", "new", "lowest"),
    [
        ("1.0", "4.0", (1, 4)),
        ("2", "8", (1, 4)),
        ("1.0", "1.5", (2, 3)),
        ("1", "0.25", (4, 1)),
        ("1.0", "0.1", (10, 1)),
    ],
)
def test_terms_are_whole_shares_in_lowest_terms(
    old: str, new: str, lowest: tuple[int, int]
) -> None:
    terms = split_terms(DATE, Decimal(old), Decimal(new))
    assert terms == SplitTerms(DATE, Decimal(lowest[0]), Decimal(lowest[1]))


@pytest.mark.parametrize(
    ("ex_date", "old", "new"),
    [
        (DATE, "1", "1"),
        (DATE, "2", "2.0"),
        (DATE, "0", "4"),
        (DATE, "1", "-2"),
        (DATE, "NaN", "4"),
        (DATE, "1", "Infinity"),
        ("2020-3-2", "1", "4"),
        ("2020-02-30", "1", "4"),
        ("2020-W10-1", "1", "4"),
        ("not-a-date", "1", "4"),
    ],
)
def test_terms_that_cannot_be_a_split_are_refused(ex_date: str, old: str, new: str) -> None:
    with pytest.raises(ValueError):
        split_terms(ex_date, Decimal(old), Decimal(new))


@pytest.mark.parametrize(
    ("fact", "others", "ambiguous", "expected"),
    [
        (None, [], False, D.ESTABLISHED),
        (None, [D.SUPERSEDED], False, D.ESTABLISHED),
        (None, [], True, D.UNRESOLVED_CONFLICT),
        (None, [D.UNRESOLVED_CONFLICT], False, D.UNRESOLVED_CONFLICT),
        (None, [D.RESOLVED_KEPT], False, D.UNRESOLVED_CONFLICT),
        ((Decimal(1), Decimal(4)), [D.ESTABLISHED], False, D.CORROBORATING),
        ((Decimal(1), Decimal(4)), [D.UNRESOLVED_CONFLICT], True, D.CORROBORATING),
        ((Decimal(1), Decimal(5)), [D.ESTABLISHED], False, D.UNRESOLVED_CONFLICT),
    ],
)
def test_a_new_report_is_judged_against_the_fact_and_the_other_reports_on_its_date(
    fact: tuple[Decimal, Decimal] | None,
    others: list[Disposition],
    ambiguous: bool,
    expected: Disposition,
) -> None:
    assert disposition_for(FOUR_FOR_ONE, fact, others, ambiguous) == expected


@pytest.mark.parametrize(
    ("disposition", "same_ratio", "expected"),
    [
        (D.ESTABLISHED, False, D.SUPERSEDED),
        (D.CORROBORATING, False, D.SUPERSEDED),
        (D.UNRESOLVED_CONFLICT, True, D.CORROBORATING),
        (D.ESTABLISHED, True, D.ESTABLISHED),
        (D.CORROBORATING, True, D.CORROBORATING),
        (D.UNRESOLVED_CONFLICT, False, D.UNRESOLVED_CONFLICT),
        (D.RESOLVED_KEPT, True, D.RESOLVED_KEPT),
        (D.RESOLVED_KEPT, False, D.RESOLVED_KEPT),
        (D.SUPERSEDED, True, D.SUPERSEDED),
    ],
)
def test_setting_the_fact_settles_the_other_reports_on_its_date(
    disposition: Disposition, same_ratio: bool, expected: Disposition
) -> None:
    assert settled(disposition, same_ratio) == expected
