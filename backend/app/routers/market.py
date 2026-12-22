from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Row, select

from app.accounting.decimals import relative_change
from app.accounting.distributions import Frequency, Pattern, frequency, pattern
from app.clock import utc_today
from app.instruments.history import history_window
from app.instruments.identity import clean_symbol, clean_symbol_id
from app.models import DividendHistory, Instrument, InstrumentProfile, PriceHistory
from app.routers.deps import ProviderDep, SessionDep, provider_errors
from app.routers.schemas import InstrumentOut, PlainDecimal, instrument_select, instruments_out

router = APIRouter(prefix="/market", tags=["market"])


class ProviderOut(BaseModel):
    key: str
    name: str
    synthetic: bool


class LookupIn(BaseModel):
    symbol: str


class ListingOut(BaseModel):
    symbol: str
    currency: str
    name: str | None


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    exchange: str | None
    asset_type: str | None
    sector: str | None
    industry: str | None
    category: str | None
    fund_family: str | None
    expense_ratio: PlainDecimal | None
    """A fraction: 0.0035 is 0.35%."""
    inception_date: str | None
    website: str | None
    description: str | None


class InstrumentDetailOut(InstrumentOut):
    profile: ProfileOut | None


class BarOut(BaseModel):
    date: str
    open: PlainDecimal | None
    high: PlainDecimal | None
    low: PlainDecimal | None
    close: PlainDecimal
    volume: int | None


class PaymentOut(BaseModel):
    ex_date: str
    pay_date: str | None
    amount: PlainDecimal
    currency: str
    change: PlainDecimal | None
    """Against the previous payment, unknown when that one was in another currency."""


class YearOut(BaseModel):
    year: str
    total: PlainDecimal
    payments: int
    to_date: bool
    """The current year, which is not over."""


class DividendsOut(BaseModel):
    frequency: Frequency | None
    pattern: Pattern | None
    payments: list[PaymentOut]
    """Newest first."""
    years: list[YearOut] | None
    """Every year from the first payment to the last, oldest first. Unknown when the payments are
    in more than one currency."""


@router.get("/provider")
def get_provider_descriptor(provider: ProviderDep) -> ProviderOut:
    return ProviderOut(key=provider.key, name=provider.name, synthetic=provider.synthetic)


@router.post("/lookup")
def lookup(body: LookupIn, provider: ProviderDep) -> list[ListingOut]:
    symbol = clean_symbol(body.symbol)
    if symbol is None:
        raise HTTPException(422, "A ticker is 1 to 12 letters, digits, dots, or hyphens.")
    with provider_errors(provider):
        listings = provider.lookup(symbol)
    return [
        ListingOut(symbol=listing.symbol, currency=listing.currency, name=listing.name)
        for listing in listings
    ]


@router.get("/instruments/{symbol_id}")
def get_instrument(symbol_id: str, session: SessionDep) -> InstrumentDetailOut:
    clean = clean_symbol_id(symbol_id)
    row = (
        session.execute(instrument_select().where(Instrument.symbol_id == clean)).first()
        if clean
        else None
    )
    if row is None:
        raise HTTPException(404, "Instrument not found")
    profile = session.get(InstrumentProfile, row.symbol_id)
    return InstrumentDetailOut(
        **instruments_out(session, [row], utc_today())[0].model_dump(),
        profile=None if profile is None else ProfileOut.model_validate(profile),
    )


@router.get("/history/{symbol_id}")
def get_history(
    symbol_id: str,
    session: SessionDep,
    range_: Annotated[str, Query(alias="range")] = "1Y",
    from_: Annotated[str | None, Query(alias="from")] = None,
    to: str | None = None,
) -> list[BarOut]:
    try:
        lower, upper = history_window(range_, from_, to, utc_today())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    clean = clean_symbol_id(symbol_id)
    if clean is None:
        return []
    query = select(
        PriceHistory.date,
        PriceHistory.open,
        PriceHistory.high,
        PriceHistory.low,
        PriceHistory.close,
        PriceHistory.volume,
    ).where(PriceHistory.symbol_id == clean)
    if lower is not None:
        query = query.where(PriceHistory.date >= lower)
    if upper is not None:
        query = query.where(PriceHistory.date <= upper)
    rows = session.execute(query.order_by(PriceHistory.date)).all()
    return [
        BarOut(
            date=row.date,
            open=row.open,
            high=row.high,
            low=row.low,
            close=row.close,
            volume=row.volume,
        )
        for row in rows
    ]


_Payment = Row[str, str | None, Decimal, str]


def _payments(rows: Sequence[_Payment]) -> list[PaymentOut]:
    return [
        PaymentOut(
            ex_date=row.ex_date,
            pay_date=row.pay_date,
            amount=row.amount,
            currency=row.currency,
            change=relative_change(row.amount, previous.amount)
            if previous is not None and previous.currency == row.currency
            else None,
        )
        for previous, row in zip([None, *rows], rows, strict=False)
    ]


def _years(rows: Sequence[_Payment], today: str) -> list[YearOut] | None:
    if len({row.currency for row in rows}) > 1:
        return None
    if not rows:
        return []
    span = range(int(rows[0].ex_date[:4]), int(rows[-1].ex_date[:4]) + 1)
    years: dict[str, list[Decimal]] = {str(year): [] for year in span}
    for row in rows:
        years[row.ex_date[:4]].append(row.amount)
    return [
        YearOut(
            year=year,
            total=sum(amounts, Decimal(0)),
            payments=len(amounts),
            to_date=year == today[:4],
        )
        for year, amounts in years.items()
    ]


@router.get("/dividends/{symbol_id}")
def get_dividends(symbol_id: str, session: SessionDep) -> DividendsOut:
    clean = clean_symbol_id(symbol_id)
    query = select(
        DividendHistory.ex_date,
        DividendHistory.pay_date,
        DividendHistory.amount,
        DividendHistory.currency,
    ).where(DividendHistory.symbol_id == clean)
    rows = [] if clean is None else session.execute(query.order_by(DividendHistory.ex_date)).all()
    return DividendsOut(
        frequency=frequency([row.ex_date for row in rows]),
        pattern=pattern([row.amount for row in rows]),
        payments=_payments(rows)[::-1],
        years=_years(rows, utc_today()),
    )
