from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.accounting.distributions import (
    Frequency,
    Pattern,
    frequency,
    pattern,
    ttm_paid,
    ttm_window,
    ttm_yield,
)

START = date(2024, 1, 5)


def _every(gap: int, count: int, start: date = START) -> list[str]:
    return [(start + timedelta(days=gap * n)).isoformat() for n in range(count)]


def _after(*days: int, start: date = START) -> list[str]:
    return [(start + timedelta(days=day)).isoformat() for day in days]


def _amounts(*values: str) -> list[Decimal]:
    return [Decimal(value) for value in values]


@pytest.mark.parametrize(
    ("gap", "expected"),
    [
        (7, Frequency.WEEKLY),
        (14, Frequency.SEMI_MONTHLY),
        (30, Frequency.MONTHLY),
        (91, Frequency.QUARTERLY),
        (182, Frequency.SEMI_ANNUAL),
        (365, Frequency.ANNUAL),
    ],
)
def test_each_cadence_band(gap: int, expected: Frequency) -> None:
    assert frequency(_every(gap, 6)) == expected


@pytest.mark.parametrize(
    ("gap", "expected"),
    [
        (11, Frequency.WEEKLY),
        (12, Frequency.SEMI_MONTHLY),
        (23, Frequency.SEMI_MONTHLY),
        (24, Frequency.MONTHLY),
        (61, Frequency.MONTHLY),
        (62, Frequency.QUARTERLY),
        (137, Frequency.QUARTERLY),
        (138, Frequency.SEMI_ANNUAL),
        (274, Frequency.SEMI_ANNUAL),
        (275, Frequency.ANNUAL),
    ],
)
def test_exact_band_boundaries(gap: int, expected: Frequency) -> None:
    assert frequency(_every(gap, 6)) == expected


def test_a_fractional_median_still_lands_in_a_band() -> None:
    assert all(frequency(_every(gap, 4)) is not None for gap in range(1, 400))
    assert frequency(_after(0, 23, 47)) == Frequency.SEMI_MONTHLY


def test_fewer_than_two_ex_dates_is_unknown() -> None:
    assert frequency([]) is None
    assert frequency(_every(30, 1)) is None


def test_two_ex_dates_give_one_gap_which_is_enough() -> None:
    assert frequency(_every(30, 2)) == Frequency.MONTHLY


def test_the_median_is_used_rather_than_the_mean() -> None:
    assert frequency(_after(0, 30, 60, 90, 120, 150, 550)) == Frequency.MONTHLY


def test_a_special_payment_does_not_reclassify_a_quarterly_payer() -> None:
    assert frequency(_after(0, 91, 182, 200, 273, 364, 455, 546)) == Frequency.QUARTERLY


def test_only_the_latest_thirteen_ex_dates_vote() -> None:
    yearly = _every(365, 10, date(2010, 1, 1))
    monthly = _every(30, 14, date.fromisoformat(yearly[-1]))[1:]
    assert frequency(yearly + monthly) == Frequency.MONTHLY


def test_ex_dates_are_ordered_before_measuring() -> None:
    assert frequency(_every(91, 6)[::-1]) == Frequency.QUARTERLY


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("0.10", "0.10", "0.10"), Pattern.STABLE),
        (("0.10", "0.10", "0.12"), Pattern.STABLE),
        (("0.10", "0.12", "0.12"), Pattern.STABLE),
        (("0.10", "0.12", "0.10"), Pattern.VARIABLE),
        (("0.10", "0.11", "0.12"), Pattern.VARIABLE),
        (("0.12", "0.10", "0.10"), Pattern.STABLE),
    ],
)
def test_pattern_compares_adjacent_payments(values: tuple[str, ...], expected: Pattern) -> None:
    assert pattern(_amounts(*values)) == expected


def test_fewer_than_three_amounts_is_unknown() -> None:
    assert pattern(_amounts("0.10")) is None
    assert pattern(_amounts("0.10", "0.10")) is None


def test_only_the_three_latest_amounts_decide() -> None:
    assert pattern(_amounts("0.99", "0.01", "0.10", "0.10", "0.10")) == Pattern.STABLE


def test_amounts_are_compared_to_four_places() -> None:
    assert pattern(_amounts("0.10001", "0.100014", "0.5")) == Pattern.STABLE
    assert pattern(_amounts("0.1000", "0.1001", "0.1002")) == Pattern.VARIABLE


def test_twice_monthly_payments_that_move() -> None:
    days = (0, 15, 31, 45, 61, 76, 90, 105, 120, 136, 150, 165, 181)
    thousandths = (210, 220, 229, 210, 230, 220, 227, 210, 219, 228, 220, 225, 227)
    assert frequency(_after(*days, start=date(2025, 7, 31))) == Frequency.SEMI_MONTHLY
    assert pattern([Decimal(n) / 1000 for n in thousandths]) == Pattern.VARIABLE


def test_month_end_payments_that_drift_then_settle() -> None:
    assert frequency(_every(30, 6, date(2026, 1, 30))) == Frequency.MONTHLY
    assert pattern(_amounts("0.19", "0.19", "0.192", "0.193", "0.193", "0.193")) == Pattern.STABLE


def test_the_ttm_window_is_the_365_dates_ending_today() -> None:
    assert ttm_window("2026-03-14") == ("2025-03-14", "2026-03-14")
    assert ttm_window("2024-03-01") == ("2023-03-02", "2024-03-01")


def test_ttm_paid_is_the_unrounded_total() -> None:
    paid = [(Decimal("0.25"), "CAD"), (Decimal("0.25"), "CAD"), (Decimal("0.257512"), "CAD")]
    assert ttm_paid(paid, "CAD") == Decimal("0.757512")


def test_ttm_paid_is_unknown_without_dividends() -> None:
    assert ttm_paid([], "USD") is None


def test_ttm_paid_is_unknown_when_an_amount_is_in_another_currency() -> None:
    paid = [(Decimal("0.50"), "CAD"), (Decimal("0.50"), "USD")]
    assert ttm_paid(paid, "CAD") is None


def test_ttm_yield_is_a_fraction_to_four_places() -> None:
    assert ttm_yield(Decimal("0.7575"), Decimal("24.10")) == Decimal("0.0314")


def test_ttm_yield_is_unknown_without_dividends() -> None:
    assert ttm_yield(None, Decimal("10")) is None


@pytest.mark.parametrize("price", [None, Decimal("0")])
def test_ttm_yield_is_unknown_without_a_price(price: Decimal | None) -> None:
    assert ttm_yield(Decimal("1"), price) is None
