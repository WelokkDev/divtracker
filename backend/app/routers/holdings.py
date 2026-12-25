from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import Row, select

from app.accounting.decimals import relative_change
from app.accounting.holdings import Valuation, totals, value
from app.accounting.positions import Unknown
from app.activity.positions import PairPosition, positions
from app.clock import utc_today
from app.instruments.fx import latest_rate
from app.instruments.identity import Currency
from app.models import Account, Instrument, Portfolio, Quote
from app.routers.deps import SessionDep
from app.routers.inputs import parse_ids
from app.routers.schemas import PlainDecimal, instrument_select

router = APIRouter(prefix="/holdings", tags=["holdings"])

_UNKNOWN = Valuation(None, None, None, None)


class HoldingOut(BaseModel):
    """Amounts without `_cad` are in the instrument's currency. A closed position carries only
    its realized P&L."""

    account_id: int
    account_name: str
    portfolio_name: str
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    quantity: PlainDecimal | None
    """0 when closed. `None` when it cannot be established."""
    avg_cost: PlainDecimal | None
    cost_basis: PlainDecimal | None
    price: PlainDecimal | None
    change_pct: PlainDecimal | None
    market_value_cad: PlainDecimal | None
    cost_basis_cad: PlainDecimal | None
    unrealized_pnl_cad: PlainDecimal | None
    unrealized_pnl_pct: PlainDecimal | None
    realized_pnl_cad: PlainDecimal | None
    """Closed positions only: each result at the FX rate recorded on its activity."""
    unknown: Unknown | None
    """Why the quantity or the basis is unknown or, once closed, the realized P&L."""


class SummaryOut(BaseModel):
    """CAD totals over the open positions where each is known, with how many each covers."""

    total_market_value_cad: PlainDecimal | None
    total_cost_basis_cad: PlainDecimal | None
    total_unrealized_pnl_cad: PlainDecimal | None
    total_unrealized_pnl_pct: PlainDecimal | None
    open_positions: int
    accounts: int
    """Accounts with an open position."""
    market_value_positions: int
    cost_basis_positions: int
    unrealized_positions: int
    unknown_quantity: int
    unknown_basis: int
    no_quote: int
    """Open positions without a price, deactivated ones included, or without a USD/CAD rate for a
    USD one."""
    fx_usd_cad: PlainDecimal | None
    quotes_as_of: datetime | None


class HoldingsOut(BaseModel):
    holdings: list[HoldingOut]
    """By symbol, currency, then account."""
    summary: SummaryOut


def _holding(
    account_id: int,
    names: tuple[str, str],
    instrument: Row[Any],
    pair: PairPosition,
    valuation: Valuation,
) -> HoldingOut:
    position = pair.position
    closed = position.quantity == 0
    account_name, portfolio_name = names
    return HoldingOut(
        account_id=account_id,
        account_name=account_name,
        portfolio_name=portfolio_name,
        symbol_id=instrument.symbol_id,
        symbol=instrument.symbol,
        currency=instrument.currency,
        display_name=instrument.display_name,
        quantity=position.quantity,
        avg_cost=None if closed else position.avg_cost,
        cost_basis=None if closed else position.cost_basis,
        price=None if closed else instrument.price,
        change_pct=None if closed else relative_change(instrument.price, instrument.previous_close),
        market_value_cad=valuation.market_value_cad,
        cost_basis_cad=valuation.cost_basis_cad,
        unrealized_pnl_cad=valuation.unrealized_pnl_cad,
        unrealized_pnl_pct=valuation.unrealized_pnl_pct,
        realized_pnl_cad=pair.realized_cad if closed else None,
        unknown=pair.unknown,
    )


@router.get("")
def get_holdings(
    session: SessionDep,
    accounts: str | None = None,
    currency: Currency | None = None,
    include_closed: bool = False,
) -> HoldingsOut:
    """Every position. One whose quantity cannot be established is always listed, never shown as
    closed."""
    held = positions(
        session, utc_today(), None if accounts is None else parse_ids(accounts, "accounts")
    )
    instruments = {
        row.symbol_id: row
        for row in session.execute(
            instrument_select()
            .add_columns(Quote.updated_at)
            .where(Instrument.symbol_id.in_({symbol_id for _, symbol_id in held}))
        )
    }
    names = {
        account_id: (account_name, portfolio_name)
        for account_id, account_name, portfolio_name in session.execute(
            select(Account.id, Account.name, Portfolio.name).join(
                Portfolio, Portfolio.id == Account.portfolio_id
            )
        )
    }
    usd_cad = latest_rate(session)
    holdings: list[HoldingOut] = []
    open_values: list[Valuation] = []
    open_accounts: set[int] = set()
    quote_times: list[datetime] = []
    unknown_quantity = unknown_basis = 0
    for (account_id, symbol_id), pair in held.items():
        instrument = instruments[symbol_id]
        quantity, cost_basis = pair.position.quantity, pair.position.cost_basis
        closed = quantity == 0
        if (currency is not None and instrument.currency != currency) or (
            closed and not include_closed
        ):
            continue
        valuation = _UNKNOWN
        if quantity is None:
            unknown_quantity += 1
        elif not closed:
            fx = Decimal(1) if instrument.currency == "CAD" else usd_cad
            valuation = value(quantity, cost_basis, instrument.price, fx)
            open_values.append(valuation)
            open_accounts.add(account_id)
            unknown_basis += cost_basis is None
        if not closed and instrument.price is not None:
            quote_times.append(instrument.updated_at)
        holdings.append(_holding(account_id, names[account_id], instrument, pair, valuation))
    holdings.sort(key=lambda row: (row.symbol, row.currency, row.account_name, row.account_id))
    total = totals(open_values)
    return HoldingsOut(
        holdings=holdings,
        summary=SummaryOut(
            total_market_value_cad=total.market_value_cad,
            total_cost_basis_cad=total.cost_basis_cad,
            total_unrealized_pnl_cad=total.unrealized_pnl_cad,
            total_unrealized_pnl_pct=total.unrealized_pnl_pct,
            open_positions=len(open_values),
            accounts=len(open_accounts),
            market_value_positions=total.market_value_count,
            cost_basis_positions=total.cost_basis_count,
            unrealized_positions=total.unrealized_count,
            unknown_quantity=unknown_quantity,
            unknown_basis=unknown_basis,
            no_quote=len(open_values) - total.market_value_count,
            fx_usd_cad=usd_cad,
            quotes_as_of=max(quote_times, default=None),
        ),
    )
