from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.clock import utc_today
from app.instruments.identity import clean_symbol_id
from app.models import Instrument, Watchlist, WatchlistItem
from app.routers.deps import ProviderDep, SessionDep, register_instrument
from app.routers.inputs import NameIn, clean_name, require
from app.routers.schemas import InstrumentOut, instrument_select, instruments_out

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


class ItemIn(BaseModel):
    symbol_id: str


class WatchlistOut(BaseModel):
    id: int
    name: str
    item_count: int


def _symbol_id(raw: str) -> str:
    symbol_id = clean_symbol_id(raw)
    if symbol_id is None:
        raise HTTPException(422, "Expected SYMBOL_CURRENCY, in USD or CAD.")
    return symbol_id


def _summaries(session: Session, *where: ColumnElement[bool]) -> list[WatchlistOut]:
    rows = session.execute(
        select(Watchlist.id, Watchlist.name, func.count(WatchlistItem.id))
        .outerjoin(WatchlistItem, WatchlistItem.watchlist_id == Watchlist.id)
        .where(*where)
        .group_by(Watchlist.id)
        .order_by(Watchlist.id)
    ).all()
    return [WatchlistOut(id=id_, name=name, item_count=count) for id_, name, count in rows]


def _items(session: Session, *where: ColumnElement[bool]) -> list[InstrumentOut]:
    rows = session.execute(
        instrument_select()
        .join(WatchlistItem, WatchlistItem.symbol_id == Instrument.symbol_id)
        .where(*where)
        .order_by(WatchlistItem.id)
    ).all()
    return instruments_out(session, rows, utc_today())


@router.get("")
def list_watchlists(session: SessionDep) -> list[WatchlistOut]:
    return _summaries(session)


@router.post("", status_code=201)
def create_watchlist(body: NameIn, session: SessionDep) -> WatchlistOut:
    watchlist = Watchlist(name=clean_name(body.name))
    session.add(watchlist)
    session.commit()
    return WatchlistOut(id=watchlist.id, name=watchlist.name, item_count=0)


@router.put("/{watchlist_id}")
def rename_watchlist(watchlist_id: int, body: NameIn, session: SessionDep) -> WatchlistOut:
    name = clean_name(body.name)
    require(session, Watchlist, watchlist_id, "Watchlist").name = name
    session.commit()
    return _summaries(session, Watchlist.id == watchlist_id)[0]


@router.delete("/{watchlist_id}", status_code=204)
def delete_watchlist(watchlist_id: int, session: SessionDep) -> None:
    session.delete(require(session, Watchlist, watchlist_id, "Watchlist"))
    session.commit()


@router.get("/{watchlist_id}/items")
def list_items(watchlist_id: int, session: SessionDep) -> list[InstrumentOut]:
    require(session, Watchlist, watchlist_id, "Watchlist")
    return _items(session, WatchlistItem.watchlist_id == watchlist_id)


@router.post("/{watchlist_id}/items", status_code=201)
def add_item(
    watchlist_id: int, body: ItemIn, session: SessionDep, provider: ProviderDep
) -> InstrumentOut:
    require(session, Watchlist, watchlist_id, "Watchlist")
    symbol_id = _symbol_id(body.symbol_id)
    if session.get(Instrument, symbol_id) is None:
        register_instrument(session, provider, symbol_id)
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
    require(session, Watchlist, watchlist_id, "Watchlist")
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
