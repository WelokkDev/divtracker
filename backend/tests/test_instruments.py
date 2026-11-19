from dataclasses import replace
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.registry import ensure_instrument
from app.models import Instrument, ProviderSymbol, Quote

MAPL_CAD = LISTINGS["DEMO:MAPL@CAD"]


class OtherProvider(DemoProvider):
    key = "other"


def _tickers(session: Session) -> set[tuple[str, str, str]]:
    return set(
        session.execute(
            select(
                ProviderSymbol.provider, ProviderSymbol.symbol_id, ProviderSymbol.provider_symbol
            )
        ).all()
    )


def test_a_new_instrument_gets_its_name_ticker_and_first_quote(session: Session) -> None:
    demo = DemoProvider()

    assert ensure_instrument(session, demo, MAPL_CAD) == "MAPL_CAD"

    instrument = session.get_one(Instrument, "MAPL_CAD")
    assert (instrument.symbol, instrument.currency) == ("MAPL", "CAD")
    assert instrument.display_name == "Maple Pipelines"
    assert _tickers(session) == {("demo", "MAPL_CAD", "DEMO:MAPL@CAD")}
    quote = session.get_one(Quote, "MAPL_CAD")
    expected = demo.quotes(["DEMO:MAPL@CAD"])["DEMO:MAPL@CAD"]
    assert (quote.price, quote.previous_close) == (expected.price, expected.previous_close)


def test_an_existing_instrument_is_not_created_or_quoted_again(session: Session) -> None:
    demo = DemoProvider()
    with patch.object(demo, "quotes", wraps=demo.quotes) as quotes:
        for _ in range(3):
            ensure_instrument(session, demo, MAPL_CAD)

    assert quotes.call_count == 1
    assert session.scalars(select(Instrument.symbol_id)).all() == ["MAPL_CAD"]


def test_a_changed_ticker_replaces_the_old_one(session: Session) -> None:
    demo = DemoProvider()
    ensure_instrument(session, demo, MAPL_CAD)
    ensure_instrument(session, demo, replace(MAPL_CAD, provider_symbol="DEMO:MAPL@TSX"))

    assert _tickers(session) == {("demo", "MAPL_CAD", "DEMO:MAPL@TSX")}


def test_each_provider_keeps_its_own_ticker(session: Session) -> None:
    ensure_instrument(session, DemoProvider(), MAPL_CAD)
    ensure_instrument(session, OtherProvider(), replace(MAPL_CAD, provider_symbol="MAPL.TO"))

    assert _tickers(session) == {
        ("demo", "MAPL_CAD", "DEMO:MAPL@CAD"),
        ("other", "MAPL_CAD", "MAPL.TO"),
    }
