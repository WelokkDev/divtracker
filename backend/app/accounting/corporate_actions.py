"""Split terms, and how a provider's report of a split stands against the recorded fact."""

from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from fractions import Fraction

from app.accounting.dates import plain_date


class Disposition(StrEnum):
    """Where a provider's report of a split stands."""

    ESTABLISHED = "established"
    CORROBORATING = "corroborating"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    RESOLVED_KEPT = "resolved_kept"
    SUPERSEDED = "superseded"


class Establishment(StrEnum):
    """How a fact came to be: from a report that met no conflict, from a report chosen to settle
    one, or entered by hand."""

    AUTOMATIC = "automatic"
    RESOLUTION = "resolution"
    MANUAL = "manual"


class Resolution(StrEnum):
    KEEP_CURRENT = "keep_current"
    USE_REPORTED = "use_reported"


_BLOCKING = frozenset({Disposition.UNRESOLVED_CONFLICT, Disposition.RESOLVED_KEPT})


@dataclass(frozen=True, order=True)
class SplitTerms:
    """`old_shares` become `new_shares` on `ex_date`, as whole numbers in lowest terms."""

    ex_date: str
    old_shares: Decimal
    new_shares: Decimal

    @property
    def ratio(self) -> tuple[Decimal, Decimal]:
        return self.old_shares, self.new_shares


def split_terms(ex_date: str, old_shares: Decimal, new_shares: Decimal) -> SplitTerms:
    """The split in lowest terms: 1.0 to 1.5 is 2 to 3. The ratio is reduced, never rounded.

    Raises `ValueError` for a date that is not `YYYY-MM-DD`, a share count that is not positive
    and finite, or equal counts. Invalid input is never repaired.
    """
    plain_date(ex_date, "ex_date")
    if not all(shares.is_finite() and shares > 0 for shares in (old_shares, new_shares)):
        raise ValueError("Share counts must be positive numbers.")
    if old_shares == new_shares:
        raise ValueError("A split changes the number of shares.")
    ratio = Fraction(new_shares) / Fraction(old_shares)
    return SplitTerms(ex_date, Decimal(ratio.denominator), Decimal(ratio.numerator))


def disposition_for(
    terms: SplitTerms,
    fact: tuple[Decimal, Decimal] | None,
    others: Collection[Disposition],
    ambiguous: bool,
) -> Disposition:
    """Where a new report stands against the ratio of the `fact` on its date and the
    dispositions of the `others` reported there. `ambiguous` means one answer gave the date more
    than one ratio.

    With a fact, the report agrees or conflicts. Without one, it establishes a fact unless the
    date is ambiguous or holds a conflict, unresolved or kept.
    """
    if fact is not None:
        return Disposition.CORROBORATING if fact == terms.ratio else Disposition.UNRESOLVED_CONFLICT
    if ambiguous or _BLOCKING.intersection(others):
        return Disposition.UNRESOLVED_CONFLICT
    return Disposition.ESTABLISHED


def settled(disposition: Disposition, same_ratio: bool) -> Disposition:
    """What becomes of a report once the fact on its date is set to a ratio, by hand or by
    resolving a conflict. A report that backed another ratio is superseded; a conflict with the
    chosen ratio now agrees."""
    if disposition in (Disposition.ESTABLISHED, Disposition.CORROBORATING) and not same_ratio:
        return Disposition.SUPERSEDED
    if disposition == Disposition.UNRESOLVED_CONFLICT and same_ratio:
        return Disposition.CORROBORATING
    return disposition
