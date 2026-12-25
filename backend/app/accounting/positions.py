"""Average-cost positions. Quantities and amounts are non-negative `Decimal` magnitudes: the side
says which way they go. A value that cannot be established is `None`, never 0."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from app.accounting.dates import plain_date

_ZERO = Decimal(0)


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class TransferType(StrEnum):
    TRANSFER_IN = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"


class Kind(StrEnum):
    """The activities that change a position."""

    BUY = "BUY"
    SELL = "SELL"
    TRANSFER_IN = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"
    STOCK_DIVIDEND = "STOCK_DIVIDEND"
    RETURN_OF_CAPITAL = "RETURN_OF_CAPITAL"


_ACQUIRE = frozenset({Kind.BUY, Kind.TRANSFER_IN, Kind.STOCK_DIVIDEND})
_DISPOSE = frozenset({Kind.SELL, Kind.TRANSFER_OUT})
_REALIZING = frozenset({Kind.SELL, Kind.RETURN_OF_CAPITAL})


class Cause(StrEnum):
    OVERDRAWN = "overdrawn"
    """More shares left than were held."""
    SPLIT = "split"
    """A split has no agreed ratio."""
    UNREADABLE = "unreadable"
    AMOUNT = "amount"
    """No amount in the instrument's currency."""
    RATE = "rate"
    """No FX rate for a realized result."""


@dataclass(frozen=True)
class Unknown:
    """The first thing that made a value unknown."""

    cause: Cause
    date: str
    kind: Kind | None = None
    """The activity at fault. `None` for a split or an unreadable activity."""


@dataclass(frozen=True)
class Event:
    event_id: str
    kind: Kind
    date: str
    quantity: Decimal
    """Zero for a return of capital."""
    amount: Decimal | None
    """`None` when unknown. By kind:

    - BUY: the total cost, commission included;
    - SELL: the net proceeds after commission;
    - TRANSFER_IN: the basis that came with the shares;
    - STOCK_DIVIDEND: the value of the shares received;
    - RETURN_OF_CAPITAL: the capital returned;
    - TRANSFER_OUT: unused, since the shares leave at average cost.
    """
    order: int = 0
    """Orders activities on the same date."""

    def __post_init__(self) -> None:
        if not isinstance(self.kind, Kind):
            raise ValueError(f"unknown kind {self.kind!r}")
        plain_date(self.date, "date")
        for name in ("quantity", "amount"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal, got {type(value).__name__}")
        if self.kind == Kind.RETURN_OF_CAPITAL:
            if self.quantity != 0:
                raise ValueError("A return of capital moves no shares.")
        elif self.quantity <= 0:
            raise ValueError(f"A {self.kind}'s quantity is a positive magnitude.")
        if self.kind != Kind.SELL and self.amount is not None and self.amount < 0:
            raise ValueError(f"A {self.kind}'s amount is a magnitude and cannot be negative.")


@dataclass(frozen=True)
class Split:
    """`old_shares` become `new_shares` on `date`. The ratio is unknown while reports disagree."""

    action_id: str
    date: str
    old_shares: Decimal | None
    new_shares: Decimal | None

    def __post_init__(self) -> None:
        plain_date(self.date, "date")


@dataclass(frozen=True)
class Position:
    quantity: Decimal | None
    cost_basis: Decimal | None
    avg_cost: Decimal | None
    realized: Mapping[str, Decimal | None] = field(default_factory=dict)
    """Realized P&L by event id, `None` when it cannot be established: one entry for each SELL,
    and one for each return of capital above the basis or against an unknown basis."""
    unknown: Unknown | None = None
    """Why the quantity, or else the basis, is unknown."""
    realized_unknown: Unknown | None = None
    """Why a realized result is unknown."""


def evaluate(
    events: Iterable[Event],
    splits: Iterable[Split],
    evaluation_date: str,
    unresolved_dates: Iterable[str] = (),
) -> Position:
    """The position after every event and split dated on or before `evaluation_date`.

    Events go in date order, then by `order`, then by event id. A split applies before an event
    on its date, and one after the last event still applies. Moving out more than is held, or
    an `unresolved_dates` entry on or before `evaluation_date`, makes the quantity unknown, and
    with it every realized result: a missing event could be anywhere before it. A split with no
    usable ratio does so from its date on, and only when shares are held.
    """
    plain_date(evaluation_date, "evaluation_date")
    walk = sorted(
        (event for event in events if event.date <= evaluation_date),
        key=lambda event: (event.date, event.order, event.event_id),
    )
    pending = sorted(
        (split for split in splits if split.date <= evaluation_date),
        key=lambda split: (split.date, split.action_id),
    )
    state = _Walk()
    applied = 0
    for event in walk:
        while applied < len(pending) and pending[applied].date <= event.date:
            state.split(pending[applied])
            applied += 1
        state.event(event)
    for split in pending[applied:]:
        state.split(split)
    unresolved = min((plain_date(day, "unresolved date") for day in unresolved_dates), default=None)
    if unresolved is not None and unresolved <= evaluation_date:
        state.lose_history(Unknown(Cause.UNREADABLE, unresolved))
    return state.result()


_NOISE = Decimal("1e-12")
_ROUNDED_PLACES = 3


def _left(held: Decimal, moved: Decimal) -> Decimal:
    """What `moved` leaves of `held`, allowing for a broker that rounds shares.

    A split can leave more decimals than a broker states. When `moved` has at least three, a
    remainder within one unit of its last digit of a whole number is that number.
    """
    left = held - moved
    places = -int(moved.as_tuple().exponent)
    unit = Decimal(1).scaleb(-places) if places >= _ROUNDED_PLACES else _NOISE
    whole = left.to_integral_value() + 0  # `+ 0` turns -0 into 0
    return whole if abs(left - whole) < unit else left


def _no_amount(event: Event) -> Unknown:
    return Unknown(Cause.AMOUNT, event.date, event.kind)


class _Walk:
    def __init__(self) -> None:
        self.quantity = _ZERO
        self.quantity_unknown: Unknown | None = None
        self.basis = _ZERO
        self.basis_unknown: Unknown | None = None
        self.realized_unknown: Unknown | None = None
        self.realized: dict[str, Decimal | None] = {}

    def lose_history(self, why: Unknown) -> None:
        if self.quantity_unknown is None or why.date < self.quantity_unknown.date:
            self.quantity_unknown = why
        self.realized_unknown = self.quantity_unknown
        self.realized = dict.fromkeys(self.realized)

    def split(self, split: Split) -> None:
        if self.quantity_unknown or self.quantity == _ZERO:
            return
        old, new = split.old_shares, split.new_shares
        if old is None or new is None or old <= 0 or new <= 0:
            self.quantity_unknown = Unknown(Cause.SPLIT, split.date)
            return
        self.quantity = self.quantity * new / old

    def event(self, event: Event) -> None:
        if self.quantity_unknown:
            if event.kind in _REALIZING:
                self._lose_result(event, self.quantity_unknown)
            return
        if event.kind in _ACQUIRE:
            self._acquire(event)
        elif event.kind in _DISPOSE:
            self._dispose(event)
        else:
            self._return_capital(event)

    def _lose_result(self, event: Event, why: Unknown) -> None:
        self.realized[event.event_id] = None
        self.realized_unknown = self.realized_unknown or why

    def _acquire(self, event: Event) -> None:
        self.quantity += event.quantity
        if event.amount is None:
            self.basis_unknown = self.basis_unknown or _no_amount(event)
        elif self.basis_unknown is None:
            self.basis += event.amount

    def _dispose(self, event: Event) -> None:
        """A SELL realizes against the basis it removes. A TRANSFER_OUT takes its share of the
        basis with it and realizes nothing."""
        sell = event.kind == Kind.SELL
        left = _left(self.quantity, event.quantity)
        if left < 0:
            self.lose_history(Unknown(Cause.OVERDRAWN, event.date, event.kind))
            if sell:
                self.realized[event.event_id] = None
            return
        removed = None
        if self.basis_unknown is None:
            kept = self.basis * left / self.quantity
            removed = self.basis - kept
            self.basis = kept
        if sell:
            if removed is not None and event.amount is not None:
                self.realized[event.event_id] = event.amount - removed
            else:
                self._lose_result(event, self.basis_unknown or _no_amount(event))
        self.quantity = left
        if self.quantity == _ZERO:
            self.basis = _ZERO
            self.basis_unknown = None

    def _return_capital(self, event: Event) -> None:
        """Lowers the basis and never the quantity. What exceeds the basis is a realized gain,
        and the basis stops at 0. With nothing held it is 0 whatever the amount."""
        if event.amount is None or self.basis_unknown:
            why = self.basis_unknown or _no_amount(event)
            if self.quantity > _ZERO:
                self.basis_unknown = why
            self._lose_result(event, why)
        elif event.amount <= self.basis:
            self.basis -= event.amount
        else:
            self.realized[event.event_id] = event.amount - self.basis
            self.basis = _ZERO

    def result(self) -> Position:
        if why := self.quantity_unknown:
            realized_unknown = self.realized_unknown or why
            return Position(None, None, None, dict(self.realized), why, realized_unknown)
        basis = self.basis if self.basis_unknown is None else None
        return Position(
            quantity=self.quantity,
            cost_basis=basis,
            avg_cost=basis / self.quantity if basis is not None and self.quantity > 0 else None,
            realized=dict(self.realized),
            unknown=self.basis_unknown,
            realized_unknown=self.realized_unknown,
        )


def realized_in_cad(position: Position, rates: Mapping[str, Decimal | None]) -> Decimal | None:
    """Every realized result converted at the FX rate recorded on its activity, summed.

    Unknown when any result or its rate is unknown. Zero when nothing was realized.
    """
    if position.realized_unknown:
        return None
    total = _ZERO
    for event_id, pnl in position.realized.items():
        rate = rates.get(event_id)
        if pnl is None or rate is None:
            return None
        total += pnl * rate
    return total
