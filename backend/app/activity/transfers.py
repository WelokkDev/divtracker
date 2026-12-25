from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, Row, select
from sqlalchemy.orm import Session

from app.accounting.positions import TransferType
from app.activity.writer import Scope, record
from app.models import Account, Activity, Instrument, Portfolio, TransferDetail
from app.models.activity import REFERENCE_MAX, Lifecycle


@dataclass(frozen=True)
class TransferEntry:
    """`basis` is the total basis that came with the shares; only a transfer in applies it."""

    account_id: int
    symbol_id: str
    direction: TransferType
    date: str
    quantity: Decimal
    basis: Decimal | None = None
    basis_currency: str | None = None
    acquired: str | None = None
    reference: str | None = None
    market_value: Decimal | None = None
    market_value_currency: str | None = None


def check_transfer(entry: TransferEntry) -> str | None:
    """Raises `ValueError` for facts that cannot go together. Returns the trimmed reference."""
    if (entry.basis is None) != (entry.basis_currency is None):
        raise ValueError("A basis needs both an amount and a currency.")
    if (entry.market_value is None) != (entry.market_value_currency is None):
        raise ValueError("A market value needs both an amount and a currency.")
    if entry.acquired is not None and entry.acquired > entry.date:
        raise ValueError("The acquisition date cannot be after the transfer.")
    reference = None if entry.reference is None else entry.reference.strip()
    if reference is not None and (not 1 <= len(reference) <= REFERENCE_MAX or "\x00" in reference):
        raise ValueError(f"A reference is 1 to {REFERENCE_MAX} characters.")
    return reference


def record_transfer(session: Session, entry: TransferEntry, now: datetime) -> Activity:
    """An active transfer with the same direction, scope, date, and facts is refused."""
    reference = check_transfer(entry)
    facts = {
        "quantity": entry.quantity,
        "transferred_basis_amount": entry.basis,
        "transferred_basis_currency": entry.basis_currency,
        "original_acquisition_date": entry.acquired,
        "counterparty_reference": reference,
        "reported_market_value_amount": entry.market_value,
        "reported_market_value_currency": entry.market_value_currency,
    }
    scope = Scope(entry.account_id, entry.symbol_id, entry.direction, entry.date)
    duplicate = f"This transfer is already recorded on {entry.date}."
    return record(session, scope, TransferDetail, facts, now, duplicate)


TransferRow = Row[Activity, TransferDetail, Instrument, str, str]


def read_transfers(
    session: Session, where: Sequence[ColumnElement[bool]] = ()
) -> Sequence[TransferRow]:
    return session.execute(
        select(Activity, TransferDetail, Instrument, Account.name, Portfolio.name)
        .join(TransferDetail, TransferDetail.activity_id == Activity.id)
        .join(Instrument, Instrument.symbol_id == Activity.symbol_id)
        .join(Account, Account.id == Activity.account_id)
        .join(Portfolio, Portfolio.id == Account.portfolio_id)
        .where(Activity.lifecycle_status == Lifecycle.ACTIVE, *where)
        .order_by(
            Activity.effective_date.desc(), Activity.same_day_order.desc(), Activity.id.desc()
        )
    ).all()
