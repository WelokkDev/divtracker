from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import seed as seed_module
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.config import Settings
from app.models import Instrument, Quote, Watchlist, WatchlistItem
from app.seed import STARTER_ITEMS, seed
from tests.test_market_providers import TinyProvider


def test_the_provider_descriptor_flags_synthetic_data(client: TestClient) -> None:
    assert client.get("/api/market/provider").json() == {
        "key": "demo",
        "name": "Demo",
        "synthetic": True,
    }


def test_a_provider_is_not_synthetic_by_default() -> None:
    assert TinyProvider.synthetic is False


def test_lookup_returns_listings_without_the_provider_symbol(client: TestClient) -> None:
    response = client.post("/api/market/lookup", json={"symbol": " mapl "})

    assert response.status_code == 200
    assert response.json() == [
        {"symbol": "MAPL", "currency": "USD", "name": "Maple Pipelines"},
        {"symbol": "MAPL", "currency": "CAD", "name": "Maple Pipelines"},
    ]


def test_lookup_of_an_unknown_ticker_is_empty(client: TestClient) -> None:
    response = client.post("/api/market/lookup", json={"symbol": "ZZZZ"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("symbol", ["", "   ", "X" * 13, "BAD SYMBOL", "A_B"])
def test_lookup_refuses_what_cannot_be_a_ticker(
    client: TestClient, demo: DemoProvider, symbol: str
) -> None:
    with patch.object(demo, "lookup", wraps=demo.lookup) as lookup:
        response = client.post("/api/market/lookup", json={"symbol": symbol})

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    lookup.assert_not_called()


def test_a_lookup_outage_is_a_502_not_an_empty_result(
    client: TestClient, demo: DemoProvider
) -> None:
    with patch.object(demo, "lookup", side_effect=ConnectionError):
        response = client.post("/api/market/lookup", json={"symbol": "MAPL"})

    assert response.status_code == 502


def test_no_get_calls_the_provider(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    seed(session)
    session.commit()
    watchlist_id = session.scalars(select(Watchlist.id)).one()

    with (
        patch.object(demo, "lookup", side_effect=AssertionError),
        patch.object(demo, "quotes", side_effect=AssertionError),
        patch.object(demo, "history", side_effect=AssertionError),
        patch.object(demo, "dividends", side_effect=AssertionError),
        patch.object(demo, "splits", side_effect=AssertionError),
        patch.object(demo, "profile", side_effect=AssertionError),
        patch.object(demo, "fx_rates", side_effect=AssertionError),
    ):
        for path in (
            "/api/market/provider",
            "/api/market/instruments/MAPL_CAD",
            "/api/market/history/MAPL_CAD",
            "/api/market/dividends/MAPL_CAD",
            "/api/instruments/MAPL_CAD/corporate-actions",
            "/api/portfolios",
            "/api/trades",
            "/api/trades/symbols",
            "/api/holdings",
            "/api/watchlists",
            f"/api/watchlists/{watchlist_id}/items",
        ):
            assert client.get(path).status_code == 200


def test_seed_creates_the_instruments_and_a_starter_watchlist(session: Session) -> None:
    assert seed(session) is True

    assert session.scalar(select(func.count()).select_from(Instrument)) == len(LISTINGS)
    assert session.scalar(select(func.count()).select_from(Quote)) == len(LISTINGS)
    assert set(session.scalars(select(WatchlistItem.symbol_id))) == set(STARTER_ITEMS)


def test_seed_leaves_a_database_with_watchlists_alone(session: Session) -> None:
    session.add(Watchlist(name="Mine"))
    session.flush()

    assert seed(session) is False

    assert session.scalars(select(Watchlist.name)).all() == ["Mine"]
    assert session.scalar(select(func.count()).select_from(Instrument)) == 0


def test_seed_refuses_to_run_against_another_provider() -> None:
    settings = Settings(market_provider="some.module:Provider")
    with (
        patch.object(seed_module, "get_settings", return_value=settings),
        patch.object(seed_module, "seed") as run,
        pytest.raises(SystemExit),
    ):
        seed_module.main()
    run.assert_not_called()
