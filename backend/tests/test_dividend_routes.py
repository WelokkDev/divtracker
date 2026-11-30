from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import DividendHistory, Instrument, Quote, Watchlist, WatchlistItem

TODAY = "2026-08-17"


@pytest.fixture(autouse=True)
def fixed_today() -> Iterator[None]:
    with (
        patch("app.routers.market.utc_today", return_value=TODAY),
        patch("app.routers.watchlist.utc_today", return_value=TODAY),
    ):
        yield


@pytest.fixture
def mapl(session: Session) -> None:
    session.add(Instrument(symbol_id="MAPL_USD", symbol="MAPL", currency="USD"))
    session.flush()
    session.add(Quote(symbol_id="MAPL_USD", price=Decimal("10.00"), updated_at=datetime.now(UTC)))
    session.flush()


def _pay(session: Session, *paid: tuple[str, str, str]) -> None:
    session.add_all(
        DividendHistory(
            symbol_id="MAPL_USD",
            ex_date=ex_date,
            amount=Decimal(amount),
            currency=currency,
            provider="demo",
        )
        for ex_date, amount, currency in paid
    )
    session.flush()


def _instrument(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/market/instruments/MAPL_USD")
    assert response.status_code == 200, response.text
    return response.json()


def _yield(client: TestClient) -> str | None:
    return _instrument(client)["ttm_yield"]


def _dividends(client: TestClient, symbol_id: str = "MAPL_USD") -> dict[str, Any]:
    response = client.get(f"/api/market/dividends/{symbol_id}")
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.usefixtures("mapl")
def test_the_window_holds_the_365_dates_ending_today(session: Session, client: TestClient) -> None:
    _pay(
        session,
        ("2025-08-17", "0.10", "USD"),
        ("2025-08-18", "0.20", "USD"),
        (TODAY, "0.40", "USD"),
        ("2026-08-18", "0.80", "USD"),
    )

    body = _instrument(client)
    assert (body["ttm_paid"], body["ttm_yield"]) == ("0.60", "0.0600")


@pytest.mark.usefixtures("mapl")
def test_no_dividends_in_the_window_is_unknown(session: Session, client: TestClient) -> None:
    _pay(session, ("2025-08-17", "0.10", "USD"))

    assert _yield(client) is None


@pytest.mark.usefixtures("mapl")
def test_an_amount_in_another_currency_makes_the_yield_unknown(
    session: Session, client: TestClient
) -> None:
    _pay(session, ("2026-02-13", "0.25", "USD"), ("2026-05-15", "0.25", "CAD"))

    assert _yield(client) is None


def test_without_a_price_only_the_yield_is_unknown(session: Session, client: TestClient) -> None:
    session.add(Instrument(symbol_id="MAPL_USD", symbol="MAPL", currency="USD"))
    session.flush()
    _pay(session, ("2026-05-15", "0.25", "USD"))

    body = _instrument(client)
    assert (body["ttm_paid"], body["ttm_yield"]) == ("0.25", None)


@pytest.mark.usefixtures("mapl")
def test_the_watchlist_and_the_symbol_page_agree(session: Session, client: TestClient) -> None:
    _pay(session, ("2026-02-13", "0.25", "USD"), ("2026-05-15", "0.26", "USD"))
    watchlist = Watchlist(name="Income")
    session.add(watchlist)
    session.flush()
    session.add(WatchlistItem(watchlist_id=watchlist.id, symbol_id="MAPL_USD"))
    session.flush()

    items = client.get(f"/api/watchlists/{watchlist.id}/items").json()

    assert items[0]["ttm_yield"] == _yield(client) == "0.0510"


def test_a_newly_added_symbol_has_its_yield(session: Session, client: TestClient) -> None:
    watchlist = Watchlist(name="Income")
    session.add(watchlist)
    session.flush()

    response = client.post(f"/api/watchlists/{watchlist.id}/items", json={"symbol_id": "MAPL_CAD"})

    assert response.status_code == 201, response.text
    assert response.json()["ttm_yield"] is not None


@pytest.mark.usefixtures("mapl")
def test_payments_come_newest_first_with_their_change(session: Session, client: TestClient) -> None:
    _pay(
        session,
        ("2026-02-13", "0.25", "USD"),
        ("2025-11-14", "0.25", "USD"),
        ("2026-05-15", "0.26", "USD"),
    )

    payments = _dividends(client)["payments"]

    assert payments == [
        {
            "ex_date": "2026-05-15",
            "pay_date": None,
            "amount": "0.26",
            "currency": "USD",
            "change": "0.0400",
        },
        {
            "ex_date": "2026-02-13",
            "pay_date": None,
            "amount": "0.25",
            "currency": "USD",
            "change": "0.0000",
        },
        {
            "ex_date": "2025-11-14",
            "pay_date": None,
            "amount": "0.25",
            "currency": "USD",
            "change": None,
        },
    ]


@pytest.mark.usefixtures("mapl")
def test_a_change_across_currencies_is_unknown(session: Session, client: TestClient) -> None:
    _pay(session, ("2026-02-13", "0.25", "USD"), ("2026-05-15", "0.35", "CAD"))

    assert [payment["change"] for payment in _dividends(client)["payments"]] == [None, None]


@pytest.mark.usefixtures("mapl")
def test_years_are_totalled_and_the_current_one_is_to_date(
    session: Session, client: TestClient
) -> None:
    _pay(
        session,
        ("2025-11-14", "0.25", "USD"),
        ("2026-02-13", "0.25", "USD"),
        ("2026-05-15", "0.26", "USD"),
    )

    assert _dividends(client)["years"] == [
        {"year": "2025", "total": "0.25", "payments": 1, "to_date": False},
        {"year": "2026", "total": "0.51", "payments": 2, "to_date": True},
    ]


@pytest.mark.usefixtures("mapl")
def test_only_years_between_payments_are_zero(session: Session, client: TestClient) -> None:
    _pay(session, ("2022-11-14", "0.25", "USD"), ("2024-02-13", "0.25", "USD"))

    assert _dividends(client)["years"] == [
        {"year": "2022", "total": "0.25", "payments": 1, "to_date": False},
        {"year": "2023", "total": "0", "payments": 0, "to_date": False},
        {"year": "2024", "total": "0.25", "payments": 1, "to_date": False},
    ]


@pytest.mark.usefixtures("mapl")
def test_payments_in_two_currencies_are_not_totalled(session: Session, client: TestClient) -> None:
    _pay(session, ("2026-02-13", "0.25", "USD"), ("2026-05-15", "0.35", "CAD"))

    assert _dividends(client)["years"] is None


@pytest.mark.usefixtures("mapl")
def test_the_series_is_classified(session: Session, client: TestClient) -> None:
    _pay(
        session,
        ("2025-11-14", "0.25", "USD"),
        ("2026-02-13", "0.25", "USD"),
        ("2026-05-15", "0.26", "USD"),
    )

    body = _dividends(client)

    assert (body["frequency"], body["pattern"]) == ("Quarterly", "Stable")


@pytest.mark.parametrize("symbol_id", ["ZZZZ_USD", "not a symbol"])
def test_an_unknown_symbol_has_no_dividends(client: TestClient, symbol_id: str) -> None:
    assert _dividends(client, symbol_id) == {
        "frequency": None,
        "pattern": None,
        "payments": [],
        "years": [],
    }
