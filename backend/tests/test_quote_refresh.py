from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.base import Listing, MarketProvider
from app.adapters.market.demo import DemoProvider
from app.instruments.identity import split_symbol_id
from app.instruments.quotes import refresh_quotes
from app.instruments.registry import provider_symbols
from app.models import Instrument, ProviderSymbol, Quote


class _OtherProvider(DemoProvider):
    key = "other"

    def lookup(self, symbol: str) -> list[Listing]:
        return []


def _add(session: Session, *symbol_ids: str) -> None:
    for symbol_id in symbol_ids:
        symbol, currency = split_symbol_id(symbol_id)
        session.add(Instrument(symbol_id=symbol_id, symbol=symbol, currency=currency))
    session.flush()


def _refresh(session: Session, provider: MarketProvider) -> int:
    return refresh_quotes(session, provider, provider_symbols(session, provider))


def test_unmapped_instruments_are_mapped_and_quoted(session: Session) -> None:
    _add(session, "MAPL_USD", "BRCH_CAD")
    demo = DemoProvider()

    assert _refresh(session, demo) == 2

    tickers = session.execute(select(ProviderSymbol.symbol_id, ProviderSymbol.provider_symbol))
    assert dict(tickers.all()) == {"MAPL_USD": "DEMO:MAPL@USD", "BRCH_CAD": "DEMO:BRCH@CAD"}
    expected = demo.quotes(["DEMO:MAPL@USD", "DEMO:BRCH@CAD"])
    stored = session.execute(select(Quote.symbol_id, Quote.price, Quote.previous_close))
    assert {symbol_id: (price, previous) for symbol_id, price, previous in stored} == {
        "MAPL_USD": (expected["DEMO:MAPL@USD"].price, expected["DEMO:MAPL@USD"].previous_close),
        "BRCH_CAD": (expected["DEMO:BRCH@CAD"].price, expected["DEMO:BRCH@CAD"].previous_close),
    }


def test_an_instrument_the_provider_does_not_list_is_left_alone(session: Session) -> None:
    _add(session, "BRCH_USD", "ZZZ_USD")

    assert _refresh(session, DemoProvider()) == 0

    assert session.scalars(select(ProviderSymbol.symbol_id)).all() == []
    assert session.scalars(select(Quote.symbol_id)).all() == []


def test_after_a_switch_an_unlisted_instrument_loses_its_price(session: Session) -> None:
    _add(session, "MAPL_USD")
    _refresh(session, DemoProvider())

    assert _refresh(session, _OtherProvider()) == 0

    assert session.execute(select(Quote.price, Quote.previous_close)).one() == (None, None)


def test_after_a_switch_a_failed_lookup_keeps_the_price(session: Session) -> None:
    _add(session, "MAPL_USD")
    _refresh(session, DemoProvider())
    before = session.execute(select(Quote.price, Quote.previous_close)).one()
    other = _OtherProvider()

    with patch.object(other, "lookup", side_effect=RuntimeError("provider down")):
        assert _refresh(session, other) == 0

    assert session.execute(select(Quote.price, Quote.previous_close)).one() == before


def test_a_failed_lookup_does_not_stop_the_others(session: Session) -> None:
    _add(session, "BRCH_CAD", "MAPL_USD")
    demo = DemoProvider()
    lookup = demo.lookup

    def failing_for_brch(symbol: str) -> list[Listing]:
        if symbol == "BRCH":
            raise RuntimeError("provider down")
        return lookup(symbol)

    with patch.object(demo, "lookup", side_effect=failing_for_brch):
        assert _refresh(session, demo) == 1

    assert session.scalars(select(Quote.symbol_id)).all() == ["MAPL_USD"]


def test_a_ticker_held_by_another_instrument_does_not_stop_the_others(session: Session) -> None:
    _add(session, "BRCH_CAD", "MAPL_CAD", "MAPL_USD")
    session.add(
        ProviderSymbol(provider="demo", symbol_id="BRCH_CAD", provider_symbol="DEMO:MAPL@CAD")
    )
    session.flush()

    _refresh(session, DemoProvider())

    tickers = session.execute(select(ProviderSymbol.symbol_id, ProviderSymbol.provider_symbol))
    assert dict(tickers.all()) == {"BRCH_CAD": "DEMO:MAPL@CAD", "MAPL_USD": "DEMO:MAPL@USD"}


def test_a_mapped_instrument_is_not_looked_up_again(session: Session) -> None:
    _add(session, "MAPL_USD")
    demo = DemoProvider()
    _refresh(session, demo)

    with patch.object(demo, "lookup", wraps=demo.lookup) as lookup:
        assert _refresh(session, demo) == 1

    assert lookup.call_count == 0


def test_a_symbol_without_a_price_loses_its_old_one(session: Session) -> None:
    _add(session, "MAPL_USD")
    demo = DemoProvider()
    _refresh(session, demo)
    before = session.scalars(select(Quote.updated_at)).one()

    with patch.object(demo, "quotes", return_value={}):
        assert _refresh(session, demo) == 0

    price, previous_close, updated_at = session.execute(
        select(Quote.price, Quote.previous_close, Quote.updated_at)
    ).one()
    assert price is None
    assert previous_close is None
    assert updated_at > before
