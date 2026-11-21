from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, PlainSerializer
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.adapters.market.base import MarketProvider
from app.instruments.identity import clean_symbol_id, split_symbol_id
from app.instruments.quotes import day_change
from app.instruments.registry import ListingTaken, ensure_instrument, find_listing
from app.models import Instrument, Quote, Watchlist, WatchlistItem
from app.routers.deps import ProviderDep, SessionDep, provider_errors

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

NAME_MAX = 100
MAX_ID = 2**31 - 1

# Plain notation: `str(Decimal)` can give `1E-7`, which the frontend's decimal schema refuses.
PlainDecimal = Annotated[
    Decimal, PlainSerializer(lambda value: format(value, "f"), return_type=str)
]


class NameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str


class ItemIn(BaseModel):
    symbol_id: str


class WatchlistOut(BaseModel):
    id: int
    name: str
    item_count: int


class ItemOut(BaseModel):
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    price: PlainDecimal | None
    change_pct: PlainDecimal | None


def _clean_name(raw: str) -> str:
    name = raw.strip()
    if not 1 <= len(name) <= NAME_MAX or "\x00" in name:
        raise HTTPException(422, f"A name is 1 to {NAME_MAX} characters.")
    return name


def _symbol_id(raw: str) -> str:
    symbol_id = clean_symbol_id(raw)
    if symbol_id is None:
        raise HTTPException(422, "Expected SYMBOL_CURRENCY, in USD or CAD.")
    return symbol_id


def _require_watchlist(session: Session, watchlist_id: int) -> Watchlist:
    watchlist = session.get(Watchlist, watchlist_id) if 0 < watchlist_id <= MAX_ID else None
    if watchlist is None:
        raise HTTPException(404, "Watchlist not found")
    return watchlist


def _summaries(session: Session, *where: ColumnElement[bool]) -> list[WatchlistOut]:
    rows = session.execute(
        select(Watchlist.id, Watchlist.name, func.count(WatchlistItem.id))
        .outerjoin(WatchlistItem, WatchlistItem.watchlist_id == Watchlist.id)
        .where(*where)
        .group_by(Watchlist.id)
        .order_by(Watchlist.id)
    ).all()
    return [WatchlistOut(id=id_, name=name, item_count=count) for id_, name, count in rows]


def _items(session: Session, *where: ColumnElement[bool]) -> list[ItemOut]:
    rows = session.execute(
        select(
            Instrument.symbol_id,
            Instrument.symbol,
            Instrument.currency,
            Instrument.display_name,
            Quote.price,
            Quote.previous_close,
        )
        .join(WatchlistItem, WatchlistItem.symbol_id == Instrument.symbol_id)
        .outerjoin(Quote, Quote.symbol_id == Instrument.symbol_id)
        .where(*where)
        .order_by(WatchlistItem.id)
    ).all()
    return [
        ItemOut(
            symbol_id=row.symbol_id,
            symbol=row.symbol,
            currency=row.currency,
            display_name=row.display_name,
            price=row.price,
            change_pct=day_change(row.price, row.previous_close),
        )
        for row in rows
    ]


def _register(session: Session, provider: MarketProvider, symbol_id: str) -> None:
    symbol, currency = split_symbol_id(symbol_id)
    with provider_errors(provider):
        listing = find_listing(provider, symbol, currency)
    if listing is None:
        raise HTTPException(404, f"{symbol} in {currency} is not listed by {provider.name}")
    try:
        ensure_instrument(session, provider, listing)
    except ListingTaken as exc:
        existing, _ = split_symbol_id(exc.symbol_id)
        raise HTTPException(
            409, f"{symbol} is already tracked as {existing}. Add {existing} instead."
        ) from exc


@router.get("")
def list_watchlists(session: SessionDep) -> list[WatchlistOut]:
    return _summaries(session)


@router.post("", status_code=201)
def create_watchlist(body: NameIn, session: SessionDep) -> WatchlistOut:
    watchlist = Watchlist(name=_clean_name(body.name))
    session.add(watchlist)
    session.commit()
    return WatchlistOut(id=watchlist.id, name=watchlist.name, item_count=0)


@router.put("/{watchlist_id}")
def rename_watchlist(watchlist_id: int, body: NameIn, session: SessionDep) -> WatchlistOut:
    name = _clean_name(body.name)
    _require_watchlist(session, watchlist_id).name = name
    session.commit()
    return _summaries(session, Watchlist.id == watchlist_id)[0]


@router.delete("/{watchlist_id}", status_code=204)
def delete_watchlist(watchlist_id: int, session: SessionDep) -> None:
    session.delete(_require_watchlist(session, watchlist_id))
    session.commit()


@router.get("/{watchlist_id}/items")
def list_items(watchlist_id: int, session: SessionDep) -> list[ItemOut]:
    _require_watchlist(session, watchlist_id)
    return _items(session, WatchlistItem.watchlist_id == watchlist_id)


@router.post("/{watchlist_id}/items", status_code=201)
def add_item(
    watchlist_id: int, body: ItemIn, session: SessionDep, provider: ProviderDep
) -> ItemOut:
    _require_watchlist(session, watchlist_id)
    symbol_id = _symbol_id(body.symbol_id)
    if session.get(Instrument, symbol_id) is None:
        _register(session, provider, symbol_id)
    added = session.execute(
        insert(WatchlistItem)
        .values(watchlist_id=watchlist_id, symbol_id=symbol_id)
        .on_conflict_do_nothing()
        .returning(WatchlistItem.id)
    ).first()
    if added is None:
        raise HTTPException(409, "Already on this watchlist")
    session.commit()
    return _items(session, WatchlistItem.id == added.id)[0]


@router.delete("/{watchlist_id}/items/{symbol_id}", status_code=204)
def remove_item(watchlist_id: int, symbol_id: str, session: SessionDep) -> None:
    _require_watchlist(session, watchlist_id)
    removed = session.execute(
        delete(WatchlistItem)
        .where(
            WatchlistItem.watchlist_id == watchlist_id,
            WatchlistItem.symbol_id == _symbol_id(symbol_id),
        )
        .returning(WatchlistItem.id)
    ).first()
    if removed is None:
        raise HTTPException(404, "Not in watchlist")
    session.commit()
