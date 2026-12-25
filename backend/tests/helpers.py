from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import fields
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.accounting.income import IncomeFacts, IncomeType
from app.accounting.positions import Side, TransferType
from app.activity.income import IncomeEntry, record_income
from app.activity.trades import TradeEntry, record_trade
from app.activity.transfers import TransferEntry, record_transfer
from app.adapters.market.demo import DemoProvider
from app.instruments.fx import USD_CAD
from app.instruments.identity import split_symbol_id
from app.models import Account, FxRate, Instrument, Portfolio
from app.models.activity import FxSource

TODAY = "2026-03-10"
MAPL = "DEMO:MAPL@USD"
BRCH = "DEMO:BRCH@CAD"
TARGETS = {BRCH: "BRCH_CAD", MAPL: "MAPL_USD"}


class OtherProvider(DemoProvider):
    key = "other"


def add_instruments(session: Session, *symbol_ids: str) -> None:
    for symbol_id in symbol_ids:
        symbol, currency = split_symbol_id(symbol_id)
        session.add(Instrument(symbol_id=symbol_id, symbol=symbol, currency=currency))
    session.flush()


def add_account(session: Session, name: str = "TFSA", portfolio: str = "Mine") -> int:
    owner = Portfolio(name=portfolio)
    session.add(owner)
    session.flush()
    account = Account(portfolio_id=owner.id, name=name)
    session.add(account)
    session.flush()
    return account.id


def add_trade(
    session: Session,
    account_id: int,
    symbol_id: str,
    side: Side,
    day: str,
    quantity: str,
    price: str,
    commission: str = "0",
    fx: str = "1",
) -> int:
    entry = TradeEntry(
        account_id=account_id,
        symbol_id=symbol_id,
        side=side,
        date=day,
        quantity=Decimal(quantity),
        price=Decimal(price),
        commission=Decimal(commission),
        fx_rate_to_cad=Decimal(fx),
        fx_rate_source=FxSource.MARKET,
    )
    return record_trade(session, entry, datetime.now(UTC)).id


def add_usd_cad(session: Session, day: str, close: str) -> None:
    session.add(FxRate(pair=USD_CAD, date=day, close=Decimal(close), provider="demo"))
    session.flush()


_DECIMAL_FACTS = {item.name for item in fields(IncomeFacts) if "Decimal" in str(item.type)}


def add_income(
    session: Session,
    account_id: int,
    symbol_id: str | None,
    event_type: str,
    day: str,
    **facts: str,
) -> int:
    """`facts` are `IncomeFacts` fields, amounts written as strings."""
    values: dict[str, Any] = {
        name: Decimal(value) if name in _DECIMAL_FACTS else value for name, value in facts.items()
    }
    entry = IncomeEntry(account_id, symbol_id, IncomeType(event_type), day, IncomeFacts(**values))
    return record_income(session, entry, datetime.now(UTC)).id


def add_transfer(
    session: Session,
    account_id: int,
    symbol_id: str,
    direction: TransferType,
    day: str,
    quantity: str,
    basis: str | None = None,
    basis_currency: str | None = None,
) -> int:
    entry = TransferEntry(
        account_id,
        symbol_id,
        direction,
        day,
        Decimal(quantity),
        None if basis is None else Decimal(basis),
        basis_currency,
    )
    return record_transfer(session, entry, datetime.now(UTC)).id


@contextmanager
def statements(session: Session) -> Iterator[list[str]]:
    """The SQL `session` sends inside the block."""
    seen: list[str] = []

    def record(*args: Any) -> None:
        seen.append(args[2])

    bind = session.connection()
    event.listen(bind, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(bind, "before_cursor_execute", record)
