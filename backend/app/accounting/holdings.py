from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.accounting.decimals import fraction


@dataclass(frozen=True)
class Valuation:
    market_value_cad: Decimal | None
    cost_basis_cad: Decimal | None
    unrealized_pnl_cad: Decimal | None
    unrealized_pnl_pct: Decimal | None
    """A fraction to four places. Unknown when the cost basis is zero."""


@dataclass(frozen=True)
class Totals:
    """Each total covers only the positions where its value is known, and says how many."""

    market_value_cad: Decimal | None
    market_value_count: int
    cost_basis_cad: Decimal | None
    cost_basis_count: int
    unrealized_pnl_cad: Decimal | None
    unrealized_pnl_pct: Decimal | None
    """Over the cost basis of exactly the positions in `unrealized_pnl_cad`."""
    unrealized_count: int


def value(
    quantity: Decimal | None,
    cost_basis: Decimal | None,
    price: Decimal | None,
    fx_to_cad: Decimal | None,
) -> Valuation:
    """`fx_to_cad` is 1 for a CAD instrument and the latest USD/CAD close for a USD one. An
    unknown cost basis withholds the cost and P&L, never the market value."""
    market = (
        quantity * price * fx_to_cad
        if quantity is not None and price is not None and price > 0 and fx_to_cad is not None
        else None
    )
    cost = cost_basis * fx_to_cad if cost_basis is not None and fx_to_cad is not None else None
    unrealized = market - cost if market is not None and cost is not None else None
    return Valuation(market, cost, unrealized, fraction(unrealized, cost))


def totals(valuations: Sequence[Valuation]) -> Totals:
    market = [v.market_value_cad for v in valuations if v.market_value_cad is not None]
    cost = [v.cost_basis_cad for v in valuations if v.cost_basis_cad is not None]
    both = [
        (v.unrealized_pnl_cad, v.cost_basis_cad)
        for v in valuations
        if v.unrealized_pnl_cad is not None and v.cost_basis_cad is not None
    ]
    unrealized = _sum([pnl for pnl, _ in both])
    return Totals(
        market_value_cad=_sum(market),
        market_value_count=len(market),
        cost_basis_cad=_sum(cost),
        cost_basis_count=len(cost),
        unrealized_pnl_cad=unrealized,
        unrealized_pnl_pct=fraction(unrealized, _sum([basis for _, basis in both])),
        unrealized_count=len(both),
    )


def _sum(values: Sequence[Decimal]) -> Decimal | None:
    return sum(values, Decimal(0)) if values else None
