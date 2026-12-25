from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounting.positions import Position, Side
from app.activity.positions import positions
from app.adapters.market.demo import DemoProvider
from app.models import Activity, Instrument, TransferDetail
from tests.helpers import TODAY, add_account, add_income, add_instruments, add_trade

URL = "/api/transfers"
SYMBOL = "MAPL_USD"
DAY = "2026-03-02"
D = Decimal


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, SYMBOL)
    account = add_account(session)
    session.commit()
    return account


def body(account: int, direction: str = "TRANSFER_IN", **values: Any) -> dict[str, Any]:
    return {
        "account_id": account,
        "direction": direction,
        "symbol_id": SYMBOL,
        "date": DAY,
        "quantity": "10",
        **values,
    }


def created(client: TestClient, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.post(URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def position(session: Session, account: int) -> Position:
    return positions(session, TODAY, pairs=[(account, SYMBOL)])[account, SYMBOL].position


def activities(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Activity)) or 0


def test_a_transfer_in_is_recorded_with_its_facts(
    session: Session, client: TestClient, account: int
) -> None:
    row = created(
        client,
        body(
            account,
            quantity="10.50",
            acquired="2020-01-02",
            reference="  From the old broker  ",
            market_value="1500.00",
            market_value_currency="CAD",
        ),
    )

    assert row["position_quantity"] == "10.50"
    assert (row["direction"], row["symbol"], row["currency"]) == ("TRANSFER_IN", "MAPL", "USD")
    assert (row["quantity"], row["basis"], row["basis_currency"]) == ("10.50", None, None)
    assert (row["acquired"], row["reference"]) == ("2020-01-02", "From the old broker")
    assert (row["market_value"], row["market_value_currency"]) == ("1500.00", "CAD")
    assert session.get_one(Activity, row["id"]).same_day_order == 0
    found = position(session, account)
    assert (found.quantity, found.cost_basis, found.realized) == (D("10.50"), None, {})


def test_the_list_returns_exact_strings_newest_first(client: TestClient, account: int) -> None:
    first = created(client, body(account, basis="1000.10", basis_currency="USD"))
    second = created(client, body(account, "TRANSFER_OUT", date="2026-03-03", quantity="4.0"))

    rows = client.get(URL).json()

    assert [row["id"] for row in rows] == [second["id"], first["id"]]
    assert (rows[1]["basis"], rows[0]["quantity"]) == ("1000.10", "4.0")
    assert set(rows[0]) == {
        "id",
        "direction",
        "date",
        "account_id",
        "account_name",
        "portfolio_name",
        "symbol_id",
        "symbol",
        "currency",
        "display_name",
        "quantity",
        "basis",
        "basis_currency",
        "acquired",
        "reference",
        "market_value",
        "market_value_currency",
    }


@pytest.mark.parametrize(
    "values",
    [
        {"quantity": "0"},
        {"quantity": "-1"},
        {"quantity": 5},
        {"quantity": "1e3"},
        {"basis": "100"},
        {"basis_currency": "USD"},
        {"basis": "-1", "basis_currency": "USD"},
        {"basis": "100", "basis_currency": "EUR"},
        {"market_value": "100"},
        {"acquired": "2020-1-2"},
        {"acquired": "2026-03-03"},
        {"reference": ""},
        {"reference": "   "},
        {"reference": "x" * 201},
        {"reference": "a\x00b"},
        {"direction": "BUY"},
        {"date": "2999-01-01"},
        {"symbol_id": "MAPL"},
        {"price": "10"},
    ],
)
def test_a_malformed_transfer_is_refused_and_writes_nothing(
    session: Session, client: TestClient, account: int, values: dict[str, Any]
) -> None:
    response = client.post(URL, json=body(account, **{"symbol_id": "OAKU_USD", **values}))

    assert response.status_code == 422, response.text
    assert activities(session) == 0
    assert session.get(Instrument, "OAKU_USD") is None


def test_a_basis_in_the_instruments_currency_joins_the_pool(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account, basis="1000", basis_currency="USD"))
    found = position(session, account)
    assert (found.quantity, found.cost_basis, found.avg_cost) == (D(10), D(1000), D(100))

    created(client, body(account, quantity="5", basis="700", basis_currency="CAD"))
    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(15), None)


def test_a_transfer_out_takes_its_share_of_the_basis_and_realizes_nothing(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, SYMBOL, Side.BUY, "2026-03-01", "10", "10")
    session.commit()

    row = created(
        client, body(account, "TRANSFER_OUT", quantity="4", basis="999", basis_currency="USD")
    )

    found = position(session, account)
    assert (found.quantity, found.cost_basis, found.avg_cost) == (D(6), D(60), D(10))
    assert found.realized == {}
    assert row["position_quantity"] == "6"
    assert session.get_one(TransferDetail, row["id"]).transferred_basis_amount == D(999)


def test_transferring_out_more_than_is_held_makes_the_quantity_unknown(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account, quantity="3"))

    row = created(client, body(account, "TRANSFER_OUT", quantity="5"))

    assert row["position_quantity"] is None
    assert row["unknown"] == {"cause": "overdrawn", "date": DAY, "kind": "TRANSFER_OUT"}
    assert position(session, account).quantity is None


def test_transfers_share_the_order_of_their_day_with_trades_and_income(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, SYMBOL, Side.BUY, DAY, "10", "10")
    session.commit()
    created(client, body(account, "TRANSFER_OUT", quantity="4"))
    created(client, body(account, quantity="2", basis="30", basis_currency="USD"))
    sale = add_trade(session, account, SYMBOL, Side.SELL, DAY, "3", "12")
    add_income(session, account, SYMBOL, "RETURN_OF_CAPITAL", DAY, currency="USD", amount="1")

    orders = session.execute(
        select(Activity.event_type, Activity.same_day_order).order_by(Activity.id)
    ).all()
    assert [tuple(row) for row in orders] == [
        ("BUY", 0),
        ("TRANSFER_OUT", 1),
        ("TRANSFER_IN", 2),
        ("SELL", 3),
        ("RETURN_OF_CAPITAL", 4),
    ]
    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(5), D("55.25"))
    assert found.realized == {str(sale): D("2.25")}


def test_a_split_scales_transferred_shares(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account, date="2026-03-01", basis="100", basis_currency="USD"))

    response = client.post(
        f"/api/instruments/{SYMBOL}/corporate-actions",
        json={"ex_date": DAY, "old_shares": "1", "new_shares": "2"},
    )

    assert response.status_code == 204
    found = position(session, account)
    assert (found.quantity, found.cost_basis, found.avg_cost) == (D(20), D(100), D(5))


def test_a_transfer_alone_is_a_holding_of_its_own_account(
    session: Session, client: TestClient, account: int
) -> None:
    other = add_account(session, "RRSP")
    session.commit()
    created(client, body(account, basis="100", basis_currency="USD"))

    holdings = client.get("/api/holdings").json()["holdings"]

    assert [(row["account_id"], row["quantity"], row["cost_basis"]) for row in holdings] == [
        (account, "10", "100")
    ]
    assert client.get("/api/holdings", params={"accounts": str(other)}).json()["holdings"] == []


def test_an_identical_transfer_is_refused(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account))

    again = client.post(URL, json=body(account))

    assert again.status_code == 409
    assert again.json()["detail"] == f"This transfer is already recorded on {DAY}."
    created(client, body(account, quantity="11"))
    assert activities(session) == 2


def test_deleting_a_transfer_out_reopens_the_holding(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account))
    out = created(client, body(account, "TRANSFER_OUT", quantity="10"))
    assert position(session, account).quantity == 0

    first = client.request("DELETE", URL, json={"ids": [out["id"]]})
    again = client.request("DELETE", URL, json={"ids": [out["id"]]})

    assert (first.json()["deleted"], again.json()["deleted"]) == (1, 0)
    assert position(session, account).quantity == D(10)
    voided = session.get_one(Activity, out["id"], populate_existing=True)
    assert (voided.lifecycle_status, voided.lifecycle_change_reason) == ("voided", "deleted")
    assert session.get(TransferDetail, out["id"]) is not None
    assert [row["direction"] for row in client.get(URL).json()] == ["TRANSFER_IN"]


def test_deleting_all_transfers_leaves_trades_alone(
    session: Session, client: TestClient, account: int
) -> None:
    trade = add_trade(session, account, SYMBOL, Side.BUY, DAY, "1", "10")
    session.commit()
    created(client, body(account))

    response = client.request("DELETE", URL, json={"all": True})

    assert response.json()["deleted"] == 1
    assert session.get_one(Activity, trade, populate_existing=True).lifecycle_status == "active"


def test_a_tracked_security_calls_no_provider_and_a_new_one_is_tracked(
    session: Session, client: TestClient, account: int, demo: DemoProvider
) -> None:
    with patch.object(demo, "lookup", side_effect=AssertionError("no provider call")):
        created(client, body(account))

    created(client, body(account, symbol_id="OAKU_USD"))
    assert session.get(Instrument, "OAKU_USD") is not None


def test_an_unknown_account_is_a_404(client: TestClient, account: int) -> None:
    assert client.post(URL, json=body(account + 1)).status_code == 404
