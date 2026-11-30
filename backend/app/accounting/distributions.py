"""Dividend cadence and trailing yield. Every input, even the evaluation date, is an argument."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from itertools import pairwise
from statistics import median

FOUR_PLACES = Decimal("0.0001")
FREQUENCY_SAMPLE = 13
PATTERN_SAMPLE = 3


class Frequency(StrEnum):
    WEEKLY = "Weekly"
    SEMI_MONTHLY = "Semi-Monthly"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    SEMI_ANNUAL = "Semi-Annual"
    ANNUAL = "Annual"


class Pattern(StrEnum):
    STABLE = "Stable"
    VARIABLE = "Variable"


def frequency(ex_dates: Sequence[str]) -> Frequency | None:
    """The cadence from the median gap between the latest 13 ex-dates. Unknown with fewer than
    two."""
    recent = sorted(ex_dates)[-FREQUENCY_SAMPLE:]
    gaps = [
        (date.fromisoformat(later) - date.fromisoformat(earlier)).days
        for earlier, later in pairwise(recent)
    ]
    if not gaps:
        return None
    days = median(gaps)
    if days <= 11:
        return Frequency.WEEKLY
    if days < 24:
        return Frequency.SEMI_MONTHLY
    if days < 62:
        return Frequency.MONTHLY
    if days < 138:
        return Frequency.QUARTERLY
    if days <= 274:
        return Frequency.SEMI_ANNUAL
    return Frequency.ANNUAL


def pattern(amounts: Sequence[Decimal]) -> Pattern | None:
    """`amounts` oldest first. Stable when either adjacent pair of the last three matches to four
    places. Unknown with fewer than three."""
    if len(amounts) < PATTERN_SAMPLE:
        return None
    first, middle, last = (amount.quantize(FOUR_PLACES) for amount in amounts[-PATTERN_SAMPLE:])
    return Pattern.STABLE if middle in (first, last) else Pattern.VARIABLE


def ttm_window(today: str) -> tuple[str, str]:
    """The trailing year as an exclusive start and an inclusive end: the 365 dates ending today."""
    return (date.fromisoformat(today) - timedelta(days=365)).isoformat(), today


def ttm_paid(dividends: Sequence[tuple[Decimal, str]], currency: str) -> Decimal | None:
    """The total per share of the `(amount, currency)` dividends in `ttm_window`.

    Unknown without dividends, or when any amount is paid in a currency other than the
    instrument's `currency`.
    """
    if not dividends or any(paid_in != currency for _, paid_in in dividends):
        return None
    return sum((amount for amount, _ in dividends), Decimal(0))


def ttm_yield(paid: Decimal | None, price: Decimal | None) -> Decimal | None:
    """`ttm_paid` over `price`, as a fraction to four places. Unknown without both."""
    if paid is None or not price:
        return None
    return (paid / price).quantize(FOUR_PLACES)
