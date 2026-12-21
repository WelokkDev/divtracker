from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Instrument, PriceHistory, Quote

TODAY = date(2026, 8, 17)
OLDEST = "2024-06-15"
DAYS = {
    date.fromisoformat(OLDEST),
    date(2025, 12, 31),
    date(2026, 1, 1),
    date(2026, 7, 31),
    date(2026, 8, 1),
    TODAY,
    *(TODAY - timedelta(days=n) for count in (30, 90, 180, 365) for n in (count, count + 1)),
}


def _iso(days_back: int) -> str:
    return (TODAY - timedelta(days=days_back)).isoformat()


@pytest.fixture(autouse=True)
def fixed_today() -> Iterator[None]:
    with patch("app.routers.market.utc_today", return_value=TODAY.isoformat()):
        yield


@pytest.fixture
def stored(session: Session) -> None:
    session.add(Instrument(symbol_id="MAPL_USD", symbol="MAPL", currency="USD"))
    session.flush()
    session.add_all(
        PriceHistory(
            symbol_id="MAPL_USD",
            date=day.isoformat(),
            close=Decimal("10.00"),
            adj_close=Decimal("9.00"),
            provider="demo",
        )
        for day in DAYS
    )
    session.flush()


def _dates(client: TestClient, **params: str) -> list[str]:
    response = client.get("/api/market/history/MAPL_USD", params=params)
    assert response.status_code == 200, response.text
    return [row["date"] for row in response.json()]


@pytest.mark.parametrize(("preset", "days"), [("1M", 30), ("3M", 90), ("6M", 180), ("1Y", 365)])
@pytest.mark.usefixtures("stored")
def test_trailing_presets_keep_their_exact_day_counts(
    client: TestClient, preset: str, days: int
) -> None:
    dates = _dates(client, range=preset)
    assert dates[0] == _iso(days)
    assert _iso(days + 1) not in dates


@pytest.mark.usefixtures("stored")
def test_mtd_starts_on_the_first_of_the_month(client: TestClient) -> None:
    dates = _dates(client, range="MTD")
    assert dates[0] == "2026-08-01"
    assert "2026-07-31" not in dates


@pytest.mark.usefixtures("stored")
def test_ytd_starts_on_january_first(client: TestClient) -> None:
    dates = _dates(client, range="YTD")
    assert dates[0] == "2026-01-01"
    assert "2025-12-31" not in dates


@pytest.mark.usefixtures("stored")
def test_all_applies_no_lower_bound(client: TestClient) -> None:
    dates = _dates(client, range="ALL")
    assert len(dates) == len(DAYS)
    assert dates[0] == OLDEST
    assert dates == sorted(dates)


@pytest.mark.usefixtures("stored")
def test_the_default_range_is_one_year(client: TestClient) -> None:
    assert _dates(client) == _dates(client, range="1Y")


@pytest.mark.usefixtures("stored")
def test_preset_spelling_is_normalized(client: TestClient) -> None:
    assert _dates(client, range="ytd") == _dates(client, range="YTD")
    assert _dates(client, range=" all ") == _dates(client, range="ALL")


@pytest.mark.usefixtures("stored")
def test_an_unknown_range_applies_no_bound(client: TestClient) -> None:
    assert _dates(client, range="nonsense") == _dates(client, range="ALL")


@pytest.mark.usefixtures("stored")
def test_a_custom_range_is_inclusive_on_both_ends(client: TestClient) -> None:
    dates = _dates(client, **{"from": _iso(91), "to": _iso(30)})
    assert dates[0] == _iso(91)
    assert dates[-1] == _iso(30)
    assert TODAY.isoformat() not in dates


@pytest.mark.usefixtures("stored")
def test_a_single_day_custom_range_is_legal(client: TestClient) -> None:
    today = TODAY.isoformat()
    assert _dates(client, **{"from": today, "to": today}) == [today]


@pytest.mark.usefixtures("stored")
def test_a_custom_range_takes_precedence_over_the_preset(client: TestClient) -> None:
    dates = _dates(client, range="1M", **{"from": "2024-01-01", "to": TODAY.isoformat()})
    assert dates[0] == OLDEST


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"from": "2026-01-01"}, "to"),
        ({"to": "2026-01-01"}, "from"),
        ({"from": "2026-06-01", "to": "2026-01-01"}, "on or before"),
    ],
)
def test_an_incomplete_or_reversed_custom_range_is_refused(
    client: TestClient, params: dict[str, str], expected: str
) -> None:
    response = client.get("/api/market/history/MAPL_USD", params=params)
    assert response.status_code == 422
    assert expected in response.json()["detail"]


@pytest.mark.parametrize(
    "bad",
    [
        "2026-13-01",
        "01-01-2026",
        "20260101",
        "not-a-date",
        "2026-01-01T00:00:00Z",
        "2026-W01-1",
        " 2026-01-01",
        "",
    ],
)
def test_malformed_custom_dates_are_refused(client: TestClient, bad: str) -> None:
    path = "/api/market/history/MAPL_USD"
    assert client.get(path, params={"from": bad, "to": "2026-06-01"}).status_code == 422
    assert client.get(path, params={"from": "2026-01-01", "to": bad}).status_code == 422


def test_history_for_an_unknown_symbol_is_empty(client: TestClient) -> None:
    response = client.get("/api/market/history/NOSUCH_USD", params={"range": "ALL"})
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("stored")
def test_a_bar_shows_the_raw_close_and_never_the_adjusted_one(client: TestClient) -> None:
    today = TODAY.isoformat()
    response = client.get("/api/market/history/MAPL_USD", params={"from": today, "to": today})
    assert response.json() == [
        {
            "date": today,
            "open": None,
            "high": None,
            "low": None,
            "close": "10.00",
            "volume": None,
        }
    ]


def test_an_instrument_comes_with_its_quote(session: Session, client: TestClient) -> None:
    session.add(
        Instrument(symbol_id="MAPL_USD", symbol="MAPL", currency="USD", display_name="Maple")
    )
    session.flush()
    session.add(
        Quote(
            symbol_id="MAPL_USD",
            price=Decimal("11.00"),
            previous_close=Decimal("10.00"),
            updated_at=TODAY,
        )
    )
    session.flush()

    assert client.get("/api/market/instruments/mapl_usd").json() == {
        "symbol_id": "MAPL_USD",
        "symbol": "MAPL",
        "currency": "USD",
        "display_name": "Maple",
        "price": "11.00",
        "change_pct": "0.1000",
        "ttm_paid": None,
        "ttm_yield": None,
        "active": True,
        "profile": None,
    }


def test_an_instrument_without_a_quote_has_no_price(session: Session, client: TestClient) -> None:
    session.add(Instrument(symbol_id="MAPL_USD", symbol="MAPL", currency="USD"))
    session.flush()

    body = client.get("/api/market/instruments/MAPL_USD").json()

    assert (body["price"], body["change_pct"]) == (None, None)


@pytest.mark.parametrize("symbol_id", ["NOSUCH_USD", "NOT-AN-ID", "MAPL_EUR"])
def test_an_unknown_instrument_is_a_404(client: TestClient, symbol_id: str) -> None:
    assert client.get(f"/api/market/instruments/{symbol_id}").status_code == 404
