from dataclasses import replace
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.base import ProviderQuote
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.quotes import refresh_quotes, relative_change
from app.instruments.registry import ensure_instrument, provider_symbols
from app.models import Instrument, ProviderSymbol, Quote, Watchlist, WatchlistItem


@pytest.fixture
def watchlist_id(session: Session) -> int:
    watchlist = Watchlist(name="Income")
    session.add(watchlist)
    session.commit()
    return watchlist.id


def _post(client: TestClient, watchlist_id: int, symbol_id: str):
    return client.post(f"/api/watchlists/{watchlist_id}/items", json={"symbol_id": symbol_id})


def _nothing_stored(session: Session) -> bool:
    return not any(
        session.scalars(select(model)).first()
        for model in (Instrument, ProviderSymbol, Quote, WatchlistItem)
    )


def test_a_new_instrument_is_created_with_its_ticker_and_first_quote(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.status_code == 201
    instrument = session.get_one(Instrument, "MAPL_CAD")
    assert (instrument.symbol, instrument.currency) == ("MAPL", "CAD")
    mapped = session.scalar(select(ProviderSymbol.provider_symbol))
    assert mapped == "DEMO:MAPL@CAD"
    quote = demo.quotes(["DEMO:MAPL@CAD"])["DEMO:MAPL@CAD"]
    assert response.json()["price"] == str(quote.price)
    assert response.json()["change_pct"] == str(relative_change(quote.price, quote.previous_close))


def test_an_existing_instrument_needs_no_provider_even_in_an_outage(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:MAPL@CAD"])
    session.commit()

    with (
        patch.object(demo, "lookup", side_effect=ConnectionError),
        patch.object(demo, "quotes", side_effect=ConnectionError),
    ):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.status_code == 201


def test_existing_and_new_instruments_look_the_same(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:OAKU@USD"])
    session.commit()

    existing = _post(client, watchlist_id, "OAKU_USD")
    created = _post(client, watchlist_id, "ELMW_USD")

    assert existing.status_code == created.status_code == 201
    assert existing.json().keys() == created.json().keys()


@pytest.mark.parametrize("symbol_id", ["ZZZZ_USD", "OAKU_CAD", "MAPL.TO_CAD"])
def test_a_ticker_not_listed_in_that_currency_is_a_404(
    session: Session, client: TestClient, watchlist_id: int, symbol_id: str
) -> None:
    response = _post(client, watchlist_id, symbol_id)

    assert response.status_code == 404
    assert "not listed by Demo" in response.json()["detail"]
    assert _nothing_stored(session)


def test_a_lookup_outage_is_not_an_unknown_ticker(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    with patch.object(demo, "lookup", side_effect=ConnectionError("secret upstream detail")):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.status_code == 502
    assert "Demo could not be reached" in response.json()["detail"]
    assert "secret" not in response.text
    assert _nothing_stored(session)


def test_a_quote_outage_still_adds_the_symbol_and_the_next_refresh_prices_it(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    with patch.object(demo, "quotes", side_effect=ConnectionError):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.status_code == 201
    assert response.json()["price"] is None

    refresh_quotes(session, demo, provider_symbols(session, demo))
    session.commit()

    items = client.get(f"/api/watchlists/{watchlist_id}/items").json()
    assert [item["symbol_id"] for item in items] == ["MAPL_CAD"]
    assert items[0]["price"] is not None


def test_a_second_spelling_of_one_provider_ticker_is_refused(
    session: Session, client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    hyphenated = replace(LISTINGS["DEMO:CDAR.B@CAD"], symbol="CDAR-B")
    assert _post(client, watchlist_id, "CDAR.B_CAD").status_code == 201

    with patch.object(demo, "lookup", return_value=[hyphenated]):
        response = _post(client, watchlist_id, "CDAR-B_CAD")

    assert response.status_code == 409
    assert response.json()["detail"] == "CDAR-B is already tracked as CDAR.B. Add CDAR.B instead."
    assert session.scalars(select(Instrument.symbol_id)).all() == ["CDAR.B_CAD"]


def test_a_symbol_with_no_price_is_added_with_null_values(
    client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    with patch.object(demo, "quotes", return_value={}):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.status_code == 201
    assert response.json()["price"] is None
    assert response.json()["change_pct"] is None


def test_a_missing_previous_close_leaves_the_change_null(
    client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    quote = ProviderQuote(price=Decimal("10.00"), previous_close=None)
    with patch.object(demo, "quotes", return_value={"DEMO:MAPL@CAD": quote}):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.json()["price"] == "10.00"
    assert response.json()["change_pct"] is None


@pytest.mark.parametrize(
    ("price", "previous_close", "expected"),
    [
        ("100.81", "100", "0.0081"),
        ("99", "100", "-0.0100"),
        ("100", "100", "0.0000"),
        ("99.9999", "100", "0.0000"),
    ],
)
def test_relative_change_is_a_fraction(price: str, previous_close: str, expected: str) -> None:
    assert format(relative_change(Decimal(price), Decimal(previous_close)), "f") == expected


@pytest.mark.parametrize(
    ("price", "previous_close"),
    [(None, Decimal(1)), (Decimal(1), None), (None, None), (Decimal(1), Decimal(0))],
)
def test_relative_change_is_unknown_without_both_prices(
    price: Decimal | None, previous_close: Decimal | None
) -> None:
    assert relative_change(price, previous_close) is None


def test_a_tiny_price_is_sent_in_plain_notation(
    client: TestClient, demo: DemoProvider, watchlist_id: int
) -> None:
    quote = ProviderQuote(price=Decimal("0.00000001"), previous_close=Decimal("0.00000001"))
    with patch.object(demo, "quotes", return_value={"DEMO:MAPL@CAD": quote}):
        response = _post(client, watchlist_id, "MAPL_CAD")

    assert response.json()["price"] == "0.00000001"
