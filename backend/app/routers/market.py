from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.instruments.history import history_window, utc_today
from app.instruments.identity import clean_symbol, clean_symbol_id
from app.models import Instrument, PriceHistory
from app.routers.deps import ProviderDep, SessionDep, provider_errors
from app.routers.schemas import InstrumentOut, PlainDecimal, instrument_out, instrument_select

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


class BarOut(BaseModel):
    date: str
    open: PlainDecimal | None
    high: PlainDecimal | None
    low: PlainDecimal | None
    close: PlainDecimal
    volume: int | None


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
def get_instrument(symbol_id: str, session: SessionDep) -> InstrumentOut:
    clean = clean_symbol_id(symbol_id)
    row = (
        session.execute(instrument_select().where(Instrument.symbol_id == clean)).first()
        if clean
        else None
    )
    if row is None:
        raise HTTPException(404, "Instrument not found")
    return instrument_out(row)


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
