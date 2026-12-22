from decimal import Decimal

import pytest

from app.accounting.decimals import fraction, positive, relative_change


@pytest.mark.parametrize(
    ("price", "previous_close", "expected"),
    [
        ("100.81", "100", "0.0081"),
        ("99", "100", "-0.0100"),
        ("100", "100", "0.0000"),
        ("99.9999", "100", "0.0000"),
    ],
)
def test_relative_change_is_a_fraction(price: str, previous_close: str, expected: str) -> None:
    assert format(relative_change(Decimal(price), Decimal(previous_close)), "f") == expected


@pytest.mark.parametrize(
    ("price", "previous_close"),
    [(None, Decimal(1)), (Decimal(1), None), (None, None), (Decimal(1), Decimal(0))],
)
def test_relative_change_is_unknown_without_both_prices(
    price: Decimal | None, previous_close: Decimal | None
) -> None:
    assert relative_change(price, previous_close) is None


def test_a_fraction_that_rounds_to_zero_is_never_negative() -> None:
    assert format(fraction(Decimal("-0.00001"), Decimal(1)), "f") == "0.0000"


@pytest.mark.parametrize("value", [None, Decimal(0), Decimal(-1), Decimal("NaN"), Decimal("Inf")])
def test_only_a_positive_finite_value_is_positive(value: Decimal | None) -> None:
    assert positive(value) is None
