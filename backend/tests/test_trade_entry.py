from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability
from app.adapters.market.demo import DemoProvider
from app.instruments.fx import USD_CAD
from app.models import Activity, FxRate, Instrument, TradeDetail
from tests.helpers import add_account

URL = "/api/trades"
FRIDAY, SATURDAY = "2026-03-06", "2026-03-07"


@pytest.fixture
def account(session: Session) -> int:
    account_id = add_account(session)
    session.commit()
    return account_id


def _post(client: TestClient, account: int, **overrides: object) -> Any:
    body = {
        "account_id": account,
        "symbol": "MAPL",
        "currency": "CAD",
        "side": "BUY",
        "trade_date": "2026-03-02",
        "quantity": "10",
        "price": "25.50",
        "commission": "4.95",
        **overrides,
    }
    return client.post(URL, json={key: value for key, value in body.items() if value is not None})


def _details(session: Session) -> list[tuple[Activity, TradeDetail]]:
    rows = session.execute(
        select(Activity, TradeDetail)
        .join(TradeDetail, TradeDetail.activity_id == Activity.id)
        .order_by(Activity.id)
    )
    return [(activity, detail) for activity, detail in rows]


def _count(session: Session, model: type[Activity] | type[Instrument]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_a_trade_is_one_active_manual_activity_with_exact_economics(
    session: Session, client: TestClient, account: int
) -> None:
    response = _post(client, account)

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["symbol_id"], body["side"], body["account_name"]) == ("MAPL_CAD", "BUY", "TFSA")
    assert (body["total_cost"], body["net_proceeds"], body["realized_pnl"]) == (
        "259.95",
        None,
        None,
    )
    assert (body["fx_rate_to_cad"], body["position_quantity"]) == ("1", "10")
    [(activity, detail)] = _details(session)
    assert (activity.lifecycle_status, activity.source, activity.same_day_order) == (
        "active",
        "manual",
        0,
    )
    assert (detail.quantity, detail.unit_price, detail.commission, detail.total_cost) == (
        Decimal(10),
        Decimal("25.50"),
        Decimal("4.95"),
        Decimal("259.95"),
    )
    assert (detail.fx_rate_to_cad, detail.fx_rate_source) == (Decimal(1), "market")


def test_a_sell_nets_the_commission_and_follows_a_buy_of_the_same_day(
    session: Session, client: TestClient, account: int
) -> None:
    _post(client, account)

    response = _post(client, account, side="SELL", quantity="4", price="30")

    assert response.status_code == 201, response.text
    assert (response.json()["net_proceeds"], response.json()["position_quantity"]) == (
        "115.05",
        "6",
    )
    assert [activity.same_day_order for activity, _ in _details(session)] == [0, 1]


def test_an_entered_rate_is_reported_even_for_cad(
    session: Session, client: TestClient, account: int
) -> None:
    _post(client, account, fx_rate_to_cad="1.0000")

    [(_, detail)] = _details(session)
    assert (detail.fx_rate_to_cad, detail.fx_rate_source) == (Decimal(1), "reported")


def test_a_usd_trade_without_a_rate_takes_the_close_on_or_before_its_date(
    session: Session, client: TestClient, account: int
) -> None:
    response = _post(client, account, currency="USD", trade_date=SATURDAY)

    assert response.status_code == 201, response.text
    friday = session.get_one(FxRate, (USD_CAD, FRIDAY)).close
    [(_, detail)] = _details(session)
    assert (detail.fx_rate_to_cad, detail.fx_rate_source) == (friday, "market")
    assert response.json()["fx_rate_to_cad"] == format(friday, "f")


def test_no_rate_at_all_is_refused_and_tracks_nothing(
    session: Session, client: TestClient, demo: DemoProvider, account: int
) -> None:
    with patch.object(demo, "lacks", frozenset({Capability.FX})):
        response = _post(client, account, currency="USD")

    assert response.status_code == 422
    assert response.json()["detail"] == "No FX rate is available for 2026-03-02. Enter one."
    assert (_count(session, Instrument), _count(session, Activity)) == (0, 0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"trade_date": "2999-01-01"},
        {"trade_date": "2026-3-2"},
        {"trade_date": "2026-02-30"},
        {"quantity": "0"},
        {"quantity": "-1"},
        {"quantity": "NaN"},
        {"quantity": 10},
        {"price": 123456789.123456789123456789},
        {"price": "1e3"},
        {"price": "0"},
        {"price": "Infinity"},
        {"commission": "-0.01"},
        {"fx_rate_to_cad": "0"},
        {"currency": "EUR"},
        {"side": "SHORT"},
        {"symbol": "BAD SYMBOL"},
        {"note": "extra"},
    ],
)
def test_a_refusal_tracks_nothing(
    session: Session, client: TestClient, account: int, overrides: dict[str, object]
) -> None:
    assert _post(client, account, **overrides).status_code == 422

    assert (_count(session, Instrument), _count(session, Activity)) == (0, 0)


@pytest.mark.parametrize("account_id", [999999, 0, 2**31])
def test_an_unknown_account_is_not_found(
    session: Session, client: TestClient, account_id: int
) -> None:
    response = _post(client, account_id)

    assert (response.status_code, response.json()["detail"]) == (404, "Account not found")
    assert _count(session, Instrument) == 0


def test_a_ticker_the_provider_does_not_list_is_not_found(
    session: Session, client: TestClient, account: int
) -> None:
    assert _post(client, account, symbol="ZZZZ").status_code == 404

    assert _count(session, Activity) == 0


def test_a_new_instrument_whose_splits_cannot_be_fetched_is_refused_and_tracks_nothing(
    session: Session, client: TestClient, demo: DemoProvider, account: int
) -> None:
    with patch.object(demo, "splits", side_effect=ConnectionError):
        response = _post(client, account)

    assert response.status_code == 502
    assert (_count(session, Instrument), _count(session, Activity)) == (0, 0)


def test_an_identical_trade_is_refused_and_a_different_one_is_recorded(
    session: Session, client: TestClient, account: int
) -> None:
    _post(client, account)

    repeated = _post(client, account, price="25.5000")
    different = _post(client, account, price="25.60")

    assert repeated.status_code == 409
    assert "already recorded" in repeated.json()["detail"]
    assert different.status_code == 201
    assert [activity.same_day_order for activity, _ in _details(session)] == [0, 1]


def test_selling_more_than_is_held_is_recorded_with_an_unknown_position(
    session: Session, client: TestClient, account: int
) -> None:
    _post(client, account)

    response = _post(client, account, side="SELL", quantity="11", trade_date="2026-03-03")

    assert response.status_code == 201
    body = response.json()
    assert (body["position_quantity"], body["realized_pnl"]) == (None, None)
    assert body["unknown"] == {"cause": "overdrawn", "date": "2026-03-03", "kind": "SELL"}
    assert _count(session, Activity) == 2
