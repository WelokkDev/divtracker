from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounting.positions import Side
from app.adapters.market.base import ProviderSplit
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.corporate_actions import record_splits
from app.instruments.registry import ensure_instrument
from app.models import CorporateActionObservation, Instrument, Quote, TradeDetail
from tests.helpers import (
    MAPL,
    TODAY,
    OtherProvider,
    add_account,
    add_instruments,
    add_trade,
    add_usd_cad,
)

URL = "/api/holdings"
NOW = datetime(2026, 3, 10, 15, 30, tzinfo=UTC)


def _quote(session: Session, symbol_id: str, price: str | None, previous: str = "10") -> None:
    session.add(
        Quote(
            symbol_id=symbol_id,
            price=None if price is None else Decimal(price),
            previous_close=Decimal(previous),
            updated_at=NOW,
        )
    )
    session.flush()


def _holdings(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _by_symbol(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["symbol_id"]: row for row in body["holdings"]}


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, "BRCH_CAD", "MAPL_USD")
    return add_account(session)


def test_a_cad_position_is_valued_at_its_quote(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "100", "9.95", "5")
    _quote(session, "BRCH_CAD", "12", previous="11.50")

    row = _by_symbol(_holdings(client))["BRCH_CAD"]

    assert {key: row[key] for key in row if key not in ("account_id", "display_name")} == {
        "account_name": "TFSA",
        "portfolio_name": "Mine",
        "symbol_id": "BRCH_CAD",
        "symbol": "BRCH",
        "currency": "CAD",
        "quantity": "100",
        "avg_cost": "10.00",
        "cost_basis": "1000.00",
        "price": "12",
        "change_pct": "0.0435",
        "market_value_cad": "1200",
        "cost_basis_cad": "1000.00",
        "unknown": None,
        "unrealized_pnl_cad": "200.00",
        "unrealized_pnl_pct": "0.2000",
        "realized_pnl_cad": None,
    }


def test_a_usd_position_is_valued_at_the_latest_fx_close_not_the_trades(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "MAPL_USD", Side.BUY, "2026-01-05", "10", "20", fx="1.35")
    _quote(session, "MAPL_USD", "25")
    add_usd_cad(session, "2026-03-06", "1.20")
    add_usd_cad(session, "2026-03-09", "1.30")

    body = _holdings(client)

    row = _by_symbol(body)["MAPL_USD"]
    assert (row["cost_basis"], row["market_value_cad"], row["cost_basis_cad"]) == (
        "200",
        "325.00",
        "260.00",
    )
    assert row["unrealized_pnl_cad"] == "65.00"
    assert body["summary"]["fx_usd_cad"] == "1.30"


def test_without_a_quote_or_fx_the_market_value_is_unknown(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "MAPL_USD", Side.BUY, "2026-01-05", "10", "20", fx="1.35")
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    _quote(session, "MAPL_USD", "25")

    body = _holdings(client)

    rows = _by_symbol(body)
    assert rows["MAPL_USD"]["market_value_cad"] is None
    assert rows["MAPL_USD"]["cost_basis_cad"] is None
    assert rows["BRCH_CAD"]["market_value_cad"] is None
    assert rows["BRCH_CAD"]["cost_basis_cad"] == "100"
    summary = body["summary"]
    assert (summary["total_market_value_cad"], summary["total_cost_basis_cad"]) == (None, "100")
    assert (summary["open_positions"], summary["no_quote"], summary["fx_usd_cad"]) == (2, 2, None)


def test_a_deactivated_instrument_has_no_market_value(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    _quote(session, "BRCH_CAD", "12")
    session.get_one(Instrument, "BRCH_CAD").active = False
    session.flush()

    body = _holdings(client)

    [row] = body["holdings"]
    assert (row["quantity"], row["price"], row["market_value_cad"]) == ("10", None, None)
    assert (body["summary"]["no_quote"], body["summary"]["total_market_value_cad"]) == (1, None)


def test_an_unknown_basis_keeps_the_market_value_and_withholds_the_rest(
    session: Session, client: TestClient, account: int
) -> None:
    unknown = add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    other = add_account(session, "RRSP")
    add_trade(session, other, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    session.execute(
        update(TradeDetail).where(TradeDetail.activity_id == unknown).values(total_cost=None)
    )
    _quote(session, "BRCH_CAD", "12")

    body = _holdings(client)

    unknown_row = next(row for row in body["holdings"] if row["account_id"] == account)
    assert (unknown_row["market_value_cad"], unknown_row["avg_cost"]) == ("120", None)
    assert (unknown_row["cost_basis_cad"], unknown_row["unrealized_pnl_cad"]) == (None, None)
    assert unknown_row["unknown"] == {"cause": "amount", "date": "2026-01-05", "kind": "BUY"}
    summary = body["summary"]
    assert (
        summary["total_market_value_cad"],
        summary["total_cost_basis_cad"],
        summary["total_unrealized_pnl_cad"],
        summary["total_unrealized_pnl_pct"],
    ) == ("240", "100", "20", "0.2000")
    assert (summary["cost_basis_positions"], summary["unknown_basis"]) == (1, 1)


def test_an_unknown_quantity_is_listed_and_never_closed(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    add_trade(session, account, "BRCH_CAD", Side.SELL, "2026-01-06", "15", "12")
    _quote(session, "BRCH_CAD", "12")

    body = _holdings(client)

    [row] = body["holdings"]
    assert (row["quantity"], row["cost_basis"], row["market_value_cad"]) == (None, None, None)
    assert row["price"] == "12"
    assert row["unknown"] == {"cause": "overdrawn", "date": "2026-01-06", "kind": "SELL"}
    summary = body["summary"]
    assert (summary["unknown_quantity"], summary["open_positions"]) == (1, 0)
    assert summary["total_market_value_cad"] is None


def test_a_closed_position_carries_its_realized_pnl_at_each_sales_rate(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "MAPL_USD", Side.BUY, "2026-01-05", "10", "10", fx="1.4")
    add_trade(session, account, "MAPL_USD", Side.SELL, "2026-02-02", "10", "13.8", fx="1.5")
    add_usd_cad(session, "2026-03-09", "9.99")

    assert _holdings(client)["holdings"] == []
    [row] = _holdings(client, include_closed="true")["holdings"]

    assert (row["quantity"], row["realized_pnl_cad"]) == ("0", "57.00")
    assert (row["price"], row["cost_basis"], row["market_value_cad"]) == (None, None, None)


def test_a_closed_position_with_an_unknown_rate_has_unknown_realized_pnl(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "MAPL_USD", Side.BUY, "2026-01-05", "10", "10")
    sell = add_trade(session, account, "MAPL_USD", Side.SELL, "2026-02-02", "10", "13")
    session.execute(
        update(TradeDetail)
        .where(TradeDetail.activity_id == sell)
        .values(fx_rate_to_cad=None, fx_rate_source=None)
    )

    [row] = _holdings(client, include_closed="true")["holdings"]

    assert (row["quantity"], row["realized_pnl_cad"]) == ("0", None)
    assert row["unknown"] == {"cause": "rate", "date": "2026-02-02", "kind": "SELL"}


def _mapl(session: Session, demo: DemoProvider) -> int:
    """MAPL_USD with the demo's 2-for-1 split of 2025-06-16, bought before it."""
    ensure_instrument(session, demo, LISTINGS[MAPL])
    account = add_account(session)
    add_trade(session, account, "MAPL_USD", Side.BUY, "2025-01-06", "10", "9.5", "5", fx="1.4")
    session.commit()
    return account


def test_a_split_after_the_last_trade_reaches_the_holding(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    _mapl(session, demo)

    row = _by_symbol(_holdings(client))["MAPL_USD"]

    assert (row["quantity"], row["cost_basis"], row["avg_cost"]) == ("20", "100.0", "5.0")


def test_a_split_entered_by_hand_changes_the_holding(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    session.commit()

    response = client.post(
        "/api/instruments/BRCH_CAD/corporate-actions",
        json={"ex_date": "2026-02-02", "old_shares": "1", "new_shares": "3"},
    )

    assert response.status_code == 204
    assert _by_symbol(_holdings(client))["BRCH_CAD"]["quantity"] == "30"


def _conflict(session: Session, ex_date: str) -> int:
    other = OtherProvider()
    reported = [ProviderSplit(ex_date, Decimal(1), Decimal(3))]
    with patch.object(other, "splits", return_value=reported):
        record_splits(session, other, "MAPL_USD", MAPL, TODAY)
    session.commit()
    return session.scalars(
        select(CorporateActionObservation.id).where(
            CorporateActionObservation.provider == "other",
            CorporateActionObservation.ex_date == ex_date,
        )
    ).one()


def test_a_conflicting_report_makes_the_quantity_unknown_until_settled(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    _mapl(session, demo)
    report = _conflict(session, "2025-06-16")
    row = _by_symbol(_holdings(client))["MAPL_USD"]
    assert row["quantity"] is None
    assert row["unknown"] == {"cause": "split", "date": "2025-06-16", "kind": None}

    response = client.post(
        f"/api/instruments/MAPL_USD/corporate-actions/conflicts/{report}",
        json={"resolution": "keep_current"},
    )

    assert response.status_code == 204
    assert _by_symbol(_holdings(client))["MAPL_USD"]["quantity"] == "20"


def test_a_conflict_dated_before_the_first_trade_changes_nothing(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    _mapl(session, demo)
    _conflict(session, "2024-06-03")

    assert _by_symbol(_holdings(client))["MAPL_USD"]["quantity"] == "20"


def test_a_conflict_dated_after_the_position_closed_changes_nothing(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    account = _mapl(session, demo)
    add_trade(session, account, "MAPL_USD", Side.SELL, "2025-06-13", "10", "12", fx="1.5")
    _conflict(session, "2025-06-16")

    [row] = _holdings(client, include_closed="true")["holdings"]

    assert (row["quantity"], row["realized_pnl_cad"], row["unknown"]) == ("0", "30.00", None)


def test_filters_select_accounts_and_currencies(
    session: Session, client: TestClient, account: int
) -> None:
    other = add_account(session, "RRSP")
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    add_trade(session, other, "MAPL_USD", Side.BUY, "2026-01-05", "10", "10")
    add_trade(session, other, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")

    rows = _holdings(client)["holdings"]
    usd = _holdings(client, currency="USD")["holdings"]
    mine = _holdings(client, accounts=str(account))["holdings"]

    assert [(row["symbol_id"], row["account_name"]) for row in rows] == [
        ("BRCH_CAD", "RRSP"),
        ("BRCH_CAD", "TFSA"),
        ("MAPL_USD", "RRSP"),
    ]
    assert [row["symbol_id"] for row in usd] == ["MAPL_USD"]
    assert [row["account_id"] for row in mine] == [account]
    assert _holdings(client)["summary"]["accounts"] == 2
    assert client.get(URL, params={"currency": "EUR"}).status_code == 422


def test_quotes_as_of_is_the_newest_quote(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, "2026-01-05", "10", "10")
    _quote(session, "BRCH_CAD", "12")

    assert _holdings(client)["summary"]["quotes_as_of"] == "2026-03-10T15:30:00Z"
