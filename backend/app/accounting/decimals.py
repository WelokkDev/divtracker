from decimal import Decimal

FOUR_PLACES = Decimal("0.0001")


def fraction(part: Decimal | None, whole: Decimal | None) -> Decimal | None:
    """`part` over `whole` to four places. Unknown without both, or when `whole` is zero."""
    if part is None or not whole:
        return None
    return (part / whole).quantize(FOUR_PLACES) + 0  # `+ 0` turns -0.0000 into 0.0000


def relative_change(value: Decimal | None, base: Decimal | None) -> Decimal | None:
    """The change from `base` to `value`, as a fraction to four places."""
    if value is None or base is None:
        return None
    return fraction(value - base, base)


def positive(value: Decimal | None) -> Decimal | None:
    """`value` if it can be a price or an amount. A NaN, zero, or negative value means unknown."""
    return value if value is not None and value.is_finite() and value > 0 else None
