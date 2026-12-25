from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from app.accounting.positions import TransferType, Unknown
from app.activity.positions import pair_of, positions
from app.activity.transfers import (
    TransferEntry,
    TransferRow,
    check_transfer,
    read_transfers,
    record_transfer,
)
from app.clock import utc_today
from app.instruments.identity import Currency, clean_symbol_id
from app.models import Account, Activity
from app.routers.deps import ProviderDep, SessionDep, refusals, track
from app.routers.inputs import activity_filters, entry_date, given_date, require
from app.routers.schemas import (
    DeletedOut,
    DeleteIn,
    MagnitudeIn,
    PlainDecimal,
    PositiveIn,
    delete_activities,
)

router = APIRouter(prefix="/transfers", tags=["transfers"])


class TransferIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: int
    direction: TransferType
    symbol_id: str
    date: str
    quantity: PositiveIn
    basis: MagnitudeIn | None = None
    """The total basis that came with the shares. Only a transfer in applies it."""
    basis_currency: Currency | None = None
    acquired: str | None = None
    """When the shares were first bought, on or before the transfer."""
    reference: str | None = None
    market_value: MagnitudeIn | None = None
    """Shown, never used in a calculation."""
    market_value_currency: Currency | None = None


class TransferOut(BaseModel):
    id: int
    direction: TransferType
    date: str
    account_id: int
    account_name: str
    portfolio_name: str
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    quantity: PlainDecimal
    basis: PlainDecimal | None
    basis_currency: str | None
    acquired: str | None
    reference: str | None
    market_value: PlainDecimal | None
    market_value_currency: str | None


class PostedTransferOut(TransferOut):
    position_quantity: PlainDecimal | None
    """The account's position after the transfer. `None` when it cannot be established."""
    unknown: Unknown | None
    """Why the position's quantity, or else its basis, is unknown."""


def _out(row: TransferRow) -> TransferOut:
    activity, detail, instrument, account_name, portfolio_name = row
    return TransferOut(
        id=activity.id,
        direction=TransferType(activity.event_type),
        date=activity.effective_date,
        account_id=activity.account_id,
        account_name=account_name,
        portfolio_name=portfolio_name,
        symbol_id=instrument.symbol_id,
        symbol=instrument.symbol,
        currency=instrument.currency,
        display_name=instrument.display_name,
        quantity=detail.quantity,
        basis=detail.transferred_basis_amount,
        basis_currency=detail.transferred_basis_currency,
        acquired=detail.original_acquisition_date,
        reference=detail.counterparty_reference,
        market_value=detail.reported_market_value_amount,
        market_value_currency=detail.reported_market_value_currency,
    )


@router.get("")
def list_transfers(
    session: SessionDep,
    from_: Annotated[str | None, Query(alias="from")] = None,
    to: str | None = None,
    accounts: str | None = None,
) -> list[TransferOut]:
    """Active transfers, newest first. Filters are inclusive; `accounts` is comma separated."""
    return [_out(row) for row in read_transfers(session, activity_filters(from_, to, accounts))]


@router.post("", status_code=201)
def enter_transfer(
    body: TransferIn, session: SessionDep, provider: ProviderDep
) -> PostedTransferOut:
    """Calls the provider only to track a security that is not tracked yet. A refused transfer
    tracks nothing."""
    today = utc_today()
    day = entry_date(body.date, "date", today, "A transfer")
    acquired = None if body.acquired is None else given_date(body.acquired, "acquired")
    symbol_id = clean_symbol_id(body.symbol_id)
    if symbol_id is None:
        raise HTTPException(422, "`symbol_id` must be SYMBOL_CURRENCY.")
    require(session, Account, body.account_id, "Account")
    entry = TransferEntry(
        account_id=body.account_id,
        symbol_id=symbol_id,
        direction=body.direction,
        date=day,
        quantity=body.quantity,
        basis=body.basis,
        basis_currency=body.basis_currency,
        acquired=acquired,
        reference=body.reference,
        market_value=body.market_value,
        market_value_currency=body.market_value_currency,
    )
    with refusals():
        check_transfer(entry)
    track(session, provider, symbol_id)
    with refusals():
        activity = record_transfer(session, entry, datetime.now(UTC))
    pair = pair_of(activity)
    position = positions(session, today, pairs=[pair])[pair].position
    row = read_transfers(session, [Activity.id == activity.id])[0]
    session.commit()
    return PostedTransferOut(
        **_out(row).model_dump(),
        position_quantity=position.quantity,
        unknown=position.unknown,
    )


@router.delete("")
def delete_transfers(body: DeleteIn, session: SessionDep) -> DeletedOut:
    return delete_activities(session, body, TransferType)
