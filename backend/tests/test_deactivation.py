from contextlib import nullcontext
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import split_terms
from app.adapters.market.base import MarketProvider
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.corporate_actions import enter_split
from app.instruments.history import HISTORY_START
from app.instruments.registry import (
    ensure_instrument,
    provider_symbols,
    refresh_each,
    refresh_history,
)
from app.models import DividendHistory, Instrument, InstrumentProfile, PriceHistory, Quote
from app.worker.main import refresh_all_quotes, refresh_all_series
from tests.helpers import BRCH, MAPL, TODAY, add_instruments

URL = "/api/instruments/MAPL_USD/active"


def _deactivate(session: Session, symbol_id: str) -> None:
    session.get_one(Instrument, symbol_id).active = False
    session.flush()


def test_an_inactive_instrument_is_never_fetched(session: Session, demo: DemoProvider) -> None:
    add_instruments(session, "MAPL_USD", "BRCH_CAD")
    _deactivate(session, "MAPL_USD")
    worker_session = patch("app.worker.main.SessionLocal")

    with worker_session as factory:
        factory.return_value = nullcontext(session)
        factory.begin.return_value = nullcontext(session)
        refresh_all_quotes(demo)
        refresh_all_series(demo)

    assert provider_symbols(session, demo) == {BRCH: "BRCH_CAD"}
    assert session.scalars(select(Quote.symbol_id)).all() == ["BRCH_CAD"]
    assert set(session.scalars(select(PriceHistory.symbol_id).distinct())) == {"BRCH_CAD"}


def test_an_instrument_deactivated_during_a_run_is_skipped(
    session: Session, demo: DemoProvider
) -> None:
    add_instruments(session, "BRCH_CAD", "MAPL_USD")
    fetched: list[str] = []

    def deactivate_mapl(
        session: Session, provider: MarketProvider, symbol_id: str, provider_symbol: str, today: str
    ) -> int:
        fetched.append(symbol_id)
        _deactivate(session, "MAPL_USD")
        return 0

    targets = {BRCH: "BRCH_CAD", MAPL: "MAPL_USD"}
    refresh_each(session, demo, targets, deactivate_mapl, "price history", TODAY)

    assert fetched == ["BRCH_CAD"]


def test_a_split_entered_on_an_inactive_instrument_fetches_nothing(
    session: Session, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS[MAPL])
    _deactivate(session, "MAPL_USD")

    with patch.object(demo, "history", side_effect=AssertionError):
        refresh_history(session, demo, "MAPL_USD")


def test_deactivating_keeps_what_is_stored(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS[MAPL])
    bars = session.scalars(select(PriceHistory.date)).all()

    assert client.post(URL, json={"active": False}).status_code == 204

    body = client.get("/api/market/instruments/MAPL_USD").json()
    assert (body["active"], body["price"], body["change_pct"]) == (False, None, None)
    assert session.get(Quote, "MAPL_USD") is not None
    assert session.scalars(select(PriceHistory.date)).all() == bars


def test_an_inactive_instrument_has_no_trailing_yield(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:SPRC@CAD"])
    _deactivate(session, "SPRC_CAD")

    body = client.get("/api/market/instruments/SPRC_CAD").json()

    assert (body["active"], body["ttm_paid"], body["ttm_yield"]) == (False, None, None)


def test_reactivating_fetches_the_full_price_series(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS[MAPL])
    _deactivate(session, "MAPL_USD")
    enter_split(session, "MAPL_USD", split_terms("2024-01-08", Decimal(1), Decimal(4)), TODAY)

    with patch.object(demo, "history", wraps=demo.history) as history:
        assert client.post(URL, json={"active": True}).status_code == 204

    assert history.call_args.args[1] == HISTORY_START


def test_reactivating_replaces_the_old_quote_and_fills_every_series(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS[MAPL])
    _deactivate(session, "MAPL_USD")
    session.execute(update(Quote).values(price=Decimal(1), previous_close=Decimal(1)))
    session.execute(delete(DividendHistory))
    session.execute(delete(InstrumentProfile))

    assert client.post(URL, json={"active": True}).status_code == 204

    assert session.scalar(select(Quote.price)) == demo.quotes([MAPL])[MAPL].price
    assert session.scalar(select(func.count()).select_from(DividendHistory))
    profile = client.get("/api/market/instruments/MAPL_USD").json()["profile"]
    assert profile["sector"] == "Energy"


def test_a_reactivation_the_provider_cannot_serve_is_refused(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS[MAPL])
    _deactivate(session, "MAPL_USD")
    session.commit()

    with patch.object(demo, "history", side_effect=ConnectionError):
        assert client.post(URL, json={"active": True}).status_code == 502

    assert session.get_one(Instrument, "MAPL_USD", populate_existing=True).active is False


def test_a_reactivated_instrument_is_fetched_again(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    add_instruments(session, "MAPL_USD")
    _deactivate(session, "MAPL_USD")

    assert client.post(URL, json={"active": True}).status_code == 204

    assert provider_symbols(session, demo) == {MAPL: "MAPL_USD"}


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/api/instruments/NOPE_USD/active", {"active": False}, 404),
        ("/api/instruments/not-an-id/active", {"active": False}, 404),
        (URL, {"active": "maybe"}, 422),
        (URL, {"active": False, "reason": "bad"}, 422),
        (URL, {}, 422),
    ],
)
def test_bad_requests_change_nothing(
    session: Session, client: TestClient, path: str, body: dict[str, object], status: int
) -> None:
    add_instruments(session, "MAPL_USD")
    session.commit()

    assert client.post(path, json=body).status_code == status

    assert session.get_one(Instrument, "MAPL_USD").active is True
