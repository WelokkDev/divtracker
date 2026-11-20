import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.instruments.identity import make_symbol_id
from app.models import Instrument, ProviderSymbol, Watchlist, WatchlistItem


def _instrument(symbol: str, currency: str) -> Instrument:
    return Instrument(symbol_id=make_symbol_id(symbol, currency), symbol=symbol, currency=currency)


def test_symbol_id_is_symbol_and_currency(session: Session) -> None:
    session.add(Instrument(symbol_id="ABC.TO_CAD", symbol="ABC", currency="CAD"))
    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("symbol", ["abc", "", " ABC"])
def test_symbol_is_uppercase_and_not_empty(session: Session, symbol: str) -> None:
    session.add(_instrument(symbol, "USD"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_currency_is_usd_or_cad(session: Session) -> None:
    session.add(_instrument("ABC", "EUR"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_a_provider_ticker_belongs_to_one_instrument(session: Session) -> None:
    session.add_all([_instrument("ABC", "USD"), _instrument("ABC", "CAD")])
    session.flush()
    session.add_all(
        [
            ProviderSymbol(provider="demo", symbol_id="ABC_USD", provider_symbol="ABC"),
            ProviderSymbol(provider="other", symbol_id="ABC_CAD", provider_symbol="ABC"),
        ]
    )
    session.flush()

    session.add(ProviderSymbol(provider="demo", symbol_id="ABC_CAD", provider_symbol="ABC"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_a_symbol_is_on_a_watchlist_at_most_once(session: Session) -> None:
    income, growth = Watchlist(name="Income"), Watchlist(name="Growth")
    session.add_all([_instrument("ABC", "USD"), income, growth])
    session.flush()
    session.add_all(
        [
            WatchlistItem(watchlist_id=income.id, symbol_id="ABC_USD"),
            WatchlistItem(watchlist_id=growth.id, symbol_id="ABC_USD"),
        ]
    )
    session.flush()

    session.add(WatchlistItem(watchlist_id=income.id, symbol_id="ABC_USD"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_a_watchlist_removes_its_items_but_not_its_instruments(session: Session) -> None:
    watchlist = Watchlist(name="Income")
    session.add_all([_instrument("ABC", "USD"), watchlist])
    session.flush()
    session.add(WatchlistItem(watchlist_id=watchlist.id, symbol_id="ABC_USD"))
    session.flush()

    session.delete(watchlist)
    session.flush()

    assert session.scalars(select(WatchlistItem.id)).all() == []
    assert session.scalars(select(Instrument.symbol_id)).all() == ["ABC_USD"]
