from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.accounting.positions import Side
from app.adapters.market.demo import DemoProvider
from app.models import Activity, IncomeDetail, Instrument
from tests.helpers import add_account, add_instruments, add_trade

URL = "/api/income"
DAY = "2026-03-02"
MINIMAL: dict[str, dict[str, str]] = {
    "DIVIDEND": {"currency": "USD", "gross_amount": "12.50"},
    "DISTRIBUTION": {"currency": "USD", "net_amount": "3.1"},
    "PAYMENT_IN_LIEU": {"currency": "USD", "gross_amount": "1"},
    "RETURN_OF_CAPITAL": {"currency": "USD", "amount": "4.25"},
    "STOCK_DIVIDEND": {"quantity": "0.5"},
    "INTEREST": {"currency": "CAD", "amount": "0.73"},
    "OTHER_INCOME": {"currency": "USD", "amount": "2"},
}


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, "MAPL_USD", "BRCH_CAD")
    account = add_account(session)
    session.commit()
    return account


def body(account: int, event_type: str = "DIVIDEND", **values: Any) -> dict[str, Any]:
    return {
        "account_id": account,
        "event_type": event_type,
        "date": DAY,
        "symbol_id": "MAPL_USD",
        **MINIMAL.get(event_type, MINIMAL["DIVIDEND"]),
        **values,
    }


def post(client: TestClient, payload: dict[str, Any]) -> Any:
    return client.post(URL, json=payload)


def created(client: TestClient, payload: dict[str, Any]) -> dict[str, Any]:
    response = post(client, payload)
    assert response.status_code == 201, response.text
    return response.json()


def activities(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Activity)) or 0


@pytest.mark.parametrize("event_type", list(MINIMAL))
def test_every_type_is_recorded_and_read_back(
    session: Session, client: TestClient, account: int, event_type: str
) -> None:
    item = created(client, body(account, event_type))

    listed = client.get(URL).json()["items"]
    assert [row["id"] for row in listed] == [item["id"]]
    assert listed[0] == item
    assert (item["event_type"], item["date"]) == (event_type, DAY)
    assert item["security"] == {
        "symbol_id": "MAPL_USD",
        "symbol": "MAPL",
        "currency": "USD",
        "display_name": None,
    }
    assert (item["account_name"], item["portfolio_name"]) == ("TFSA", "Mine")


def test_a_distribution_keeps_every_fact_it_was_given(
    session: Session, client: TestClient, account: int
) -> None:
    item = created(
        client,
        body(
            account,
            gross_amount="100.10",
            net_amount="85.085",
            withholding_tax_amount="15.015",
            withholding_tax_currency="USD",
            per_share_rate="0.2502",
            ex_date="2026-02-20",
            pay_date="2026-03-02",
            fx_rate_to_cad="1.3512",
        ),
    )

    assert item["gross"] == {"value": "100.10", "currency": "USD", "derived": False}
    assert item["net"] == {"value": "85.085", "currency": "USD", "derived": False}
    assert item["withholding"] == {"value": "15.015", "currency": "USD", "derived": False}
    assert (item["per_share_rate"], item["ex_date"], item["pay_date"]) == (
        "0.2502",
        "2026-02-20",
        "2026-03-02",
    )
    assert (item["fx_rate_to_cad"], item["consistent"]) == ("1.3512", True)
    stored = session.get_one(IncomeDetail, item["id"])
    assert stored.fx_rate_source == "reported"


def test_an_unknown_withholding_stays_unknown_and_a_zero_stays_zero(
    client: TestClient, account: int
) -> None:
    unknown = created(client, body(account, gross_amount="100"))
    zero = created(
        client,
        body(
            account,
            gross_amount="100",
            withholding_tax_amount="0",
            withholding_tax_currency="USD",
            date="2026-03-03",
        ),
    )

    assert (unknown["withholding"], unknown["net"]) == (None, None)
    assert zero["withholding"] == {"value": "0", "currency": "USD", "derived": False}
    assert zero["net"] == {"value": "100", "currency": "USD", "derived": True}
    assert unknown["fx_rate_to_cad"] is None


@pytest.mark.parametrize(("typed", "stored"), [(".5", "0.5"), ("5.", "5"), (" 12.50 ", "12.50")])
def test_an_amount_may_be_typed_loosely(
    client: TestClient, account: int, typed: str, stored: str
) -> None:
    item = created(client, body(account, gross_amount=typed))

    assert item["gross"]["value"] == stored


def test_a_refused_amount_says_how_to_send_one(client: TestClient, account: int) -> None:
    response = post(client, body(account, gross_amount=12.5))

    [error] = response.json()["detail"]
    assert error["msg"] == 'Send a number as a string of digits, such as "12.50".'


def test_a_cad_payment_converts_at_1_and_a_usd_one_only_at_an_entered_rate(
    session: Session, client: TestClient, account: int
) -> None:
    cad = created(client, body(account, "INTEREST", symbol_id=None))
    usd = created(client, body(account))

    assert (cad["fx_rate_to_cad"], usd["fx_rate_to_cad"]) == ("1", None)
    assert session.get_one(IncomeDetail, cad["id"]).fx_rate_source == "market"
    assert session.get_one(IncomeDetail, usd["id"]).fx_rate_source is None


@pytest.mark.parametrize(
    "values",
    [
        {"gross_amount": 12.5},
        {"gross_amount": 12},
        {"gross_amount": "1e3"},
        {"gross_amount": "NaN"},
        {"gross_amount": "Infinity"},
        {"gross_amount": "12,5"},
        {"gross_amount": ""},
        {"gross_amount": "."},
        {"gross_amount": "-1"},
        {"fx_rate_to_cad": "0"},
        {"date": "2026-3-2"},
        {"date": "2026-03-02T00:00:00"},
        {"date": "2999-01-01"},
        {"ex_date": "2026-2-20"},
        {"event_type": "BUY"},
        {"currency": "EUR"},
        {"currency": "usd"},
        {"symbol_id": "MAPL"},
        {"amount": "1"},
        {"gross_amount": None},
        {"withholding_tax_amount": "1"},
        {"quantity": "1"},
        {"note": "extra"},
    ],
)
def test_a_malformed_or_impossible_entry_is_refused_and_writes_nothing(
    session: Session, client: TestClient, account: int, values: dict[str, Any]
) -> None:
    response = post(client, body(account, **values))

    assert response.status_code == 422, response.text
    assert activities(session) == 0


@pytest.mark.parametrize(
    ("event_type", "values"),
    [
        ("STOCK_DIVIDEND", {"currency": "USD"}),
        ("STOCK_DIVIDEND", {"quantity": "0"}),
        ("STOCK_DIVIDEND", {"fx_rate_to_cad": "1.3"}),
        ("RETURN_OF_CAPITAL", {"amount": None}),
        ("DIVIDEND", {"symbol_id": None}),
        ("INTEREST", {"pay_date": DAY}),
    ],
)
def test_each_type_takes_only_its_own_facts(
    session: Session, client: TestClient, account: int, event_type: str, values: dict[str, Any]
) -> None:
    response = post(client, body(account, event_type, **values))

    assert response.status_code == 422, response.text
    assert "2026" not in response.json()["detail"]
    assert activities(session) == 0


def test_an_untracked_security_is_tracked(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account, symbol_id="OAKU_USD"))

    assert session.get(Instrument, "OAKU_USD") is not None


def test_a_refused_entry_tracks_nothing(session: Session, client: TestClient, account: int) -> None:
    response = post(client, body(account, symbol_id="OAKU_USD", amount="1"))

    assert response.status_code == 422
    assert session.get(Instrument, "OAKU_USD") is None


def test_an_unlisted_security_is_a_404(client: TestClient, account: int) -> None:
    assert post(client, body(account, symbol_id="ZZZZ_USD")).status_code == 404


def test_a_tracked_security_calls_no_provider(
    client: TestClient, account: int, demo: DemoProvider
) -> None:
    with patch.object(demo, "lookup", side_effect=AssertionError("no provider call")):
        created(client, body(account))


def test_an_unknown_account_is_a_404_and_tracks_nothing(
    session: Session, client: TestClient, account: int
) -> None:
    response = post(client, body(account + 1, symbol_id="OAKU_USD"))

    assert response.status_code == 404
    assert session.get(Instrument, "OAKU_USD") is None


def test_income_takes_its_place_among_the_trades_of_its_day(
    session: Session, client: TestClient, account: int
) -> None:
    add_trade(session, account, "MAPL_USD", Side.BUY, DAY, "10", "10")
    session.commit()

    dividend = created(client, body(account))
    capital = created(client, body(account, "RETURN_OF_CAPITAL"))

    assert session.get_one(Activity, dividend["id"]).same_day_order == 1
    assert session.get_one(Activity, capital["id"]).same_day_order == 2


def test_an_identical_entry_is_refused_and_a_different_one_recorded(
    session: Session, client: TestClient, account: int
) -> None:
    created(client, body(account))

    again = post(client, body(account))
    assert again.status_code == 409
    assert again.json()["detail"] == f"This dividend is already recorded on {DAY}."
    created(client, body(account, gross_amount="12.51"))
    assert activities(session) == 2


def test_interest_may_name_no_security(session: Session, client: TestClient, account: int) -> None:
    first = created(client, body(account, "INTEREST", symbol_id=None))
    second = created(client, body(account, "INTEREST", symbol_id=None, amount="0.74"))

    assert first["security"] is None
    orders = {session.get_one(Activity, item["id"]).same_day_order for item in (first, second)}
    assert orders == {0}
    assert post(client, body(account, "INTEREST", symbol_id=None)).status_code == 409


def test_deleting_voids_income_and_leaves_trades_alone(
    session: Session, client: TestClient, account: int
) -> None:
    trade = add_trade(session, account, "MAPL_USD", Side.BUY, DAY, "10", "10")
    session.commit()
    item = created(client, body(account))
    created(client, body(account, "INTEREST", symbol_id=None))

    first = client.request("DELETE", URL, json={"ids": [item["id"], trade, 2**40]})
    again = client.request("DELETE", URL, json={"ids": [item["id"]]})
    rest = client.request("DELETE", URL, json={"all": True})

    assert [response.json()["deleted"] for response in (first, again, rest)] == [1, 0, 1]
    assert client.get(URL).json()["items"] == []
    voided = session.get_one(Activity, item["id"], populate_existing=True)
    assert (voided.lifecycle_status, voided.lifecycle_change_reason) == ("voided", "deleted")
    assert session.get_one(Activity, trade, populate_existing=True).lifecycle_status == "active"
    assert created(client, body(account))["id"] != item["id"]
