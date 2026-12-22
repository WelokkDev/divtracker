from datetime import datetime
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounting.positions import Side
from app.activity.trades import void_trades
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.registry import ensure_instrument
from app.models import Activity, Instrument, PriceHistory, Quote, TradeDetail
from tests.helpers import add_account, add_instruments, add_trade

URL = "/api/trades"


def _delete(client: TestClient, **body: object) -> int:
    response = client.request("DELETE", URL, json=body)
    assert response.status_code == 200, response.text
    return response.json()["deleted"]


def _realized(client: TestClient) -> dict[int, str | None]:
    trades = client.get(URL).json()["trades"]
    return {row["id"]: row["realized_pnl"] for row in trades if row["side"] == "SELL"}


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, "BRCH_CAD")
    return add_account(session)


def test_deleting_voids_the_trade_and_keeps_it(
    session: Session, client: TestClient, account: int
) -> None:
    trade = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    session.commit()

    assert _delete(client, ids=[trade]) == 1

    activity = session.get_one(Activity, trade, populate_existing=True)
    assert activity.lifecycle_status == "voided"
    assert activity.lifecycle_change_reason == "deleted"
    assert isinstance(activity.lifecycle_changed_at, datetime)
    assert session.get(TradeDetail, trade) is not None
    assert client.get(URL).json()["total"] == 0


def test_a_retry_and_unknown_ids_void_nothing(
    session: Session, client: TestClient, account: int
) -> None:
    trade = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    session.commit()
    _delete(client, ids=[trade])
    changed_at = session.get_one(Activity, trade).lifecycle_changed_at

    assert _delete(client, ids=[trade, 0, -1, 999999, 2**40]) == 0

    assert session.get_one(Activity, trade, populate_existing=True).lifecycle_changed_at == (
        changed_at
    )


def test_deleting_a_buy_rewrites_the_realized_pnl_of_a_later_sell(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "100", "10")
    second = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-06", "100", "20")
    sell = add_trade(session, account, "BRCH_CAD", Side.SELL, "2026-01-07", "100", "25")
    session.commit()
    assert _realized(client) == {sell: "1000"}

    _delete(client, ids=[second])

    assert _realized(client) == {sell: "1500"}


def test_deleting_what_a_sell_needed_leaves_its_pnl_unknown_never_zero(
    session: Session, client: TestClient, account: int
) -> None:
    buy = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "100", "10")
    sell = add_trade(session, account, "BRCH_CAD", Side.SELL, "2026-01-07", "50", "15")
    session.commit()

    _delete(client, ids=[buy])

    assert _realized(client) == {sell: None}


def test_deleting_everything_leaves_instruments_and_market_data(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:MAPL@USD"])
    account = add_account(session)
    for day in ("2026-01-05", "2026-01-06"):
        add_trade(session, account, "MAPL_USD", Side.BUY, day, "1", "10")
    session.commit()
    bars = session.scalar(select(func.count()).select_from(PriceHistory))

    assert _delete(client, all=True) == 2
    assert _delete(client, all=True) == 0

    assert session.get(Instrument, "MAPL_USD") is not None
    assert session.get(Quote, "MAPL_USD") is not None
    assert session.scalar(select(func.count()).select_from(PriceHistory)) == bars


def test_a_trade_entered_again_is_new_and_takes_a_new_order(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    account = add_account(session)
    session.commit()
    body = {
        "account_id": account,
        "symbol": "BRCH",
        "currency": "CAD",
        "side": "BUY",
        "trade_date": "2026-01-05",
        "quantity": "10",
        "price": "10",
    }
    first = client.post(URL, json=body).json()["id"]
    _delete(client, ids=[first])

    again = client.post(URL, json=body)

    assert again.status_code == 201
    assert again.json()["id"] != first
    orders = session.scalars(select(Activity.same_day_order).order_by(Activity.id)).all()
    assert orders == [0, 1]


def test_a_failed_delete_voids_nothing(session: Session, client: TestClient, account: int) -> None:
    trade = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    session.commit()

    def void_then_fail(*args: Any, **kwargs: Any) -> int:
        void_trades(*args, **kwargs)
        raise RuntimeError("boom")

    with (
        patch("app.routers.trades.void_trades", side_effect=void_then_fail),
        pytest.raises(RuntimeError),
    ):
        client.request("DELETE", URL, json={"all": True})

    assert session.get_one(Activity, trade, populate_existing=True).lifecycle_status == "active"
