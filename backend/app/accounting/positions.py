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


@dataclass(frozen=True)
class Trade:
    event_id: str
    side: Side
    date: str
    quantity: Decimal
    amount: Decimal | None
    """A BUY's total cost or a SELL's net proceeds, commission included. `None` when unknown."""
    order: int = 0
    """Orders trades on the same date."""

    def __post_init__(self) -> None:
        if not isinstance(self.side, Side):
            raise ValueError(f"unknown side {self.side!r}")
        plain_date(self.date, "date")
        for name in ("quantity", "amount"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal, got {type(value).__name__}")
        if self.quantity <= 0:
            raise ValueError("A trade's quantity is a positive magnitude.")
        if self.side == Side.BUY and self.amount is not None and self.amount < 0:
            raise ValueError("A BUY's cost is a magnitude and cannot be negative.")


@dataclass(frozen=True)
class Split:
    """`old_shares` become `new_shares` on `date`. Only recorded facts are passed in."""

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
    """Each SELL's realized P&L by event id, `None` when it cannot be established."""
    realized_known: bool = True


def evaluate(
    trades: Iterable[Trade],
    splits: Iterable[Split],
    evaluation_date: str,
    unresolved_dates: Iterable[str] = (),
) -> Position:
    """The position after every trade and split dated on or before `evaluation_date`.

    Trades go in date order, then by `order`, then by event id. A split applies before a trade on
    its date, and one after the last trade still applies. Selling more than is held, a split with
    no usable ratio, or an `unresolved_dates` entry on or before `evaluation_date` makes the
    quantity unknown, and with it every realized result: a missing trade could be anywhere
    before it.
    """
    plain_date(evaluation_date, "evaluation_date")
    walk = sorted(
        (trade for trade in trades if trade.date <= evaluation_date),
        key=lambda trade: (trade.date, trade.order, trade.event_id),
    )
    pending = sorted(
        (split for split in splits if split.date <= evaluation_date),
        key=lambda split: (split.date, split.action_id),
    )
    state = _Walk()
    applied = 0
    for trade in walk:
        while applied < len(pending) and pending[applied].date <= trade.date:
            state.split(pending[applied])
            applied += 1
        state.trade(trade)
    for split in pending[applied:]:
        state.split(split)
    if any(plain_date(day, "unresolved date") <= evaluation_date for day in unresolved_dates):
        state.lose_quantity()
    return state.result()


class _Walk:
    def __init__(self) -> None:
        self.quantity = _ZERO
        self.quantity_known = True
        self.basis = _ZERO
        self.basis_known = True
        self.realized_known = True
        self.realized: dict[str, Decimal | None] = {}

    def lose_quantity(self) -> None:
        self.quantity_known = False
        self.basis_known = False
        self.realized_known = False
        self.realized = dict.fromkeys(self.realized)

    def split(self, split: Split) -> None:
        if not self.quantity_known or self.quantity == _ZERO:
            return
        old, new = split.old_shares, split.new_shares
        if old is None or new is None or old <= 0 or new <= 0:
            self.lose_quantity()
            return
        self.quantity = self.quantity * new / old

    def trade(self, trade: Trade) -> None:
        if not self.quantity_known:
            if trade.side == Side.SELL:
                self.realized[trade.event_id] = None
            return
        if trade.side == Side.BUY:
            self._buy(trade)
        else:
            self._sell(trade)

    def _buy(self, trade: Trade) -> None:
        self.quantity += trade.quantity
        if trade.amount is None:
            self.basis_known = False
        elif self.basis_known:
            self.basis += trade.amount

    def _sell(self, trade: Trade) -> None:
        if trade.quantity > self.quantity:
            self.lose_quantity()
            self.realized[trade.event_id] = None
            return
        removed = None
        if self.basis_known:
            removed = (
                self.basis
                if trade.quantity == self.quantity
                else self.basis * trade.quantity / self.quantity
            )
            self.basis -= removed
        if removed is not None and trade.amount is not None:
            self.realized[trade.event_id] = trade.amount - removed
        else:
            self.realized[trade.event_id] = None
            self.realized_known = False
        self.quantity -= trade.quantity
        if self.quantity == _ZERO:
            self.basis = _ZERO
            self.basis_known = True

    def result(self) -> Position:
        if not self.quantity_known:
            return Position(None, None, None, dict(self.realized), realized_known=False)
        basis = self.basis if self.basis_known else None
        return Position(
            quantity=self.quantity,
            cost_basis=basis,
            avg_cost=basis / self.quantity if basis is not None and self.quantity > 0 else None,
            realized=dict(self.realized),
            realized_known=self.realized_known,
        )


def realized_in_cad(position: Position, rates: Mapping[str, Decimal | None]) -> Decimal | None:
    """Every SELL's realized P&L converted at the FX rate recorded on that SELL, summed.

    Unknown when any SELL's P&L or rate is unknown. Zero when nothing was sold.
    """
    if not position.realized_known:
        return None
    total = _ZERO
    for event_id, pnl in position.realized.items():
        rate = rates.get(event_id)
        if pnl is None or rate is None:
            return None
        total += pnl * rate
    return total
