from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.accounting.positions import Position, Side, TransferType
from app.activity.positions import PairPosition, positions
from app.activity.writer import void
from app.models import Activity, IncomeDetail
from app.models.activity import Lifecycle, Source
from tests.helpers import (
    TODAY,
    add_account,
    add_income,
    add_instruments,
    add_trade,
    add_transfer,
    statements,
)

D = Decimal
SYMBOL = "MAPL_USD"
D1, D2, D3 = "2026-01-05", "2026-02-02", "2026-03-02"


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, SYMBOL, "BRCH_CAD")
    return add_account(session)


def held(session: Session, account: int, symbol_id: str = SYMBOL) -> PairPosition:
    return positions(session, TODAY, pairs=[(account, symbol_id)])[account, symbol_id]


def position(session: Session, account: int) -> Position:
    return held(session, account).position


def shape(found: Position) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    return found.quantity, found.cost_basis, found.avg_cost


def buy(session: Session, account: int, day: str = D1, quantity: str = "10") -> int:
    return add_trade(session, account, SYMBOL, Side.BUY, day, quantity, "10")


def sell(session: Session, account: int, day: str, quantity: str, price: str) -> int:
    return add_trade(session, account, SYMBOL, Side.SELL, day, quantity, price)


def stock_dividend(session: Session, account: int, day: str, quantity: str, **facts: str) -> int:
    return add_income(session, account, SYMBOL, "STOCK_DIVIDEND", day, quantity=quantity, **facts)


def roc(
    session: Session, account: int, day: str, amount: str, currency: str = "USD", **facts: str
) -> int:
    return add_income(
        session,
        account,
        SYMBOL,
        "RETURN_OF_CAPITAL",
        day,
        currency=currency,
        amount=amount,
        **facts,
    )


def unknown_basis(session: Session, account: int) -> None:
    add_transfer(session, account, SYMBOL, TransferType.TRANSFER_IN, D1, "10")


def test_a_stock_dividend_adds_its_shares_and_their_value(session: Session, account: int) -> None:
    buy(session, account)
    stock_dividend(
        session, account, D2, "2", reported_value_amount="30", reported_value_currency="USD"
    )

    found = position(session, account)

    assert (found.quantity, found.cost_basis) == (D(12), D(130))
    assert found.realized == {}


@pytest.mark.parametrize(
    "value", [{}, {"reported_value_amount": "30", "reported_value_currency": "CAD"}]
)
def test_a_stock_dividend_without_a_value_in_the_instruments_currency_loses_the_basis(
    session: Session, account: int, value: dict[str, str]
) -> None:
    buy(session, account)
    dividend = stock_dividend(session, account, D2, "2", **value)

    assert shape(position(session, account)) == (D(12), None, None)
    stored = session.get_one(IncomeDetail, dividend, populate_existing=True)
    assert stored.reported_value_currency == value.get("reported_value_currency")


def test_cash_in_lieu_changes_neither_quantity_nor_basis(session: Session, account: int) -> None:
    buy(session, account)
    stock_dividend(
        session,
        account,
        D2,
        "2",
        reported_value_amount="30",
        reported_value_currency="USD",
        cash_in_lieu_amount="4.75",
        cash_in_lieu_currency="USD",
    )

    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(12), D(130))


def test_a_stock_dividend_after_the_basis_is_lost_keeps_only_the_shares(
    session: Session, account: int
) -> None:
    unknown_basis(session, account)
    stock_dividend(
        session, account, D2, "2", reported_value_amount="30", reported_value_currency="USD"
    )

    assert shape(position(session, account)) == (D(12), None, None)


def test_a_return_of_capital_lowers_the_basis(session: Session, account: int) -> None:
    buy(session, account)
    roc(session, account, D2, "40")

    found = position(session, account)
    assert shape(found) == (D(10), D(60), D(6))
    assert found.realized == {}


def test_a_return_of_capital_above_the_basis_realizes_the_excess(
    session: Session, account: int
) -> None:
    buy(session, account)
    capital = roc(session, account, D2, "130")

    found = position(session, account)
    assert shape(found) == (D(10), D(0), D(0))
    assert found.realized == {str(capital): D(30)}


def test_a_return_of_capital_on_an_unknown_basis_invents_nothing(
    session: Session, account: int
) -> None:
    unknown_basis(session, account)
    capital = roc(session, account, D2, "40")

    found = position(session, account)
    assert shape(found) == (D(10), None, None)
    assert found.realized == {str(capital): None}


def test_a_return_of_capital_in_another_currency_is_never_converted(
    session: Session, account: int
) -> None:
    buy(session, account)
    capital = roc(session, account, D2, "40", currency="CAD")

    found = position(session, account)
    assert shape(found) == (D(10), None, None)
    assert found.realized == {str(capital): None}
    stored = session.get_one(IncomeDetail, capital, populate_existing=True)
    assert (stored.amount, stored.currency) == (D(40), "CAD")


def test_a_return_of_capital_with_nothing_held_is_all_gain(session: Session, account: int) -> None:
    capital = roc(session, account, D1, "5")

    found = position(session, account)
    assert found.quantity == 0
    assert found.realized == {str(capital): D(5)}


def same_day(session: Session, account: int, *order: str) -> dict[str, int]:
    record = {
        "BUY": lambda: buy(session, account),
        "ROC": lambda: roc(session, account, D1, "130"),
        "SD": lambda: stock_dividend(
            session, account, D1, "2", reported_value_amount="20", reported_value_currency="USD"
        ),
        "SELL": lambda: sell(session, account, D1, "6", "15"),
    }
    return {name: record[name]() for name in order}


def test_activities_on_one_date_go_in_the_order_they_were_recorded(
    session: Session, account: int
) -> None:
    ids = same_day(session, account, "BUY", "ROC", "SD", "SELL")

    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(6), D(10))
    assert found.realized == {str(ids["ROC"]): D(30), str(ids["SELL"]): D(80)}


def test_no_kind_of_activity_jumps_the_order(session: Session, account: int) -> None:
    ids = same_day(session, account, "SELL", "BUY", "ROC", "SD")

    found = position(session, account)
    assert found.quantity is None
    assert found.realized == {str(ids["SELL"]): None, str(ids["ROC"]): None}


def test_a_return_of_capital_before_a_sale_changes_the_basis_it_removes(
    session: Session, account: int
) -> None:
    buy(session, account)
    roc(session, account, D2, "40")
    sale = sell(session, account, D2, "5", "10")

    found = position(session, account)
    assert shape(found) == (D(5), D(30), D(6))
    assert found.realized == {str(sale): D(20)}


def test_a_stock_dividend_decides_whether_a_sale_on_its_date_oversells(
    session: Session, account: int
) -> None:
    buy(session, account)
    stock_dividend(
        session, account, D2, "2", reported_value_amount="20", reported_value_currency="USD"
    )
    sale = sell(session, account, D2, "12", "12.5")

    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(0), D(0))
    assert found.realized == {str(sale): D(30)}


def test_a_sale_recorded_before_the_stock_dividend_oversells(
    session: Session, account: int
) -> None:
    buy(session, account)
    sale = sell(session, account, D2, "12", "12.5")
    stock_dividend(
        session, account, D2, "2", reported_value_amount="20", reported_value_currency="USD"
    )

    found = position(session, account)
    assert found.quantity is None
    assert found.realized == {str(sale): None}


def test_voided_activities_count_for_nothing(session: Session, account: int) -> None:
    buy(session, account)
    capital = roc(session, account, D1, "130")
    void(session, [capital], ["RETURN_OF_CAPITAL"], datetime.now(UTC))
    stock_dividend(
        session, account, D1, "1", reported_value_amount="10", reported_value_currency="USD"
    )

    found = position(session, account)
    assert shape(found) == (D(11), D(110), D(10))
    assert found.realized == {}


def test_a_split_on_the_date_comes_before_every_activity(
    session: Session, client: TestClient, account: int
) -> None:
    buy(session, account)
    stock_dividend(
        session, account, D2, "2", reported_value_amount="20", reported_value_currency="USD"
    )
    roc(session, account, D2, "50")
    session.commit()

    response = client.post(
        f"/api/instruments/{SYMBOL}/corporate-actions",
        json={"ex_date": D2, "old_shares": "1", "new_shares": "2"},
    )

    assert response.status_code == 204
    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(22), D(70))


def test_a_stock_dividend_alone_is_a_position(session: Session, account: int) -> None:
    stock_dividend(
        session, account, D1, "3", reported_value_amount="33", reported_value_currency="USD"
    )

    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(3), D(33))


def test_cash_income_changes_no_position(session: Session, account: int) -> None:
    buy(session, account)
    add_income(session, account, SYMBOL, "DIVIDEND", D2, currency="USD", gross_amount="5")
    add_income(session, account, SYMBOL, "INTEREST", D2, currency="USD", amount="1")
    add_income(session, account, None, "INTEREST", D2, currency="CAD", amount="1")

    found = position(session, account)
    assert (found.quantity, found.cost_basis) == (D(10), D(100))
    assert found.realized == {}


def test_reading_positions_takes_the_same_queries_however_many_activities(
    session: Session, account: int
) -> None:
    buy(session, account)
    for amount in ("1", "2", "3", "4", "5"):
        roc(session, account, D1, amount)
        stock_dividend(
            session, account, D2, "1", reported_value_amount=amount, reported_value_currency="USD"
        )
    add_income(session, account, SYMBOL, "DIVIDEND", D2, currency="USD", gross_amount="1")
    with statements(session) as few:
        positions(session, TODAY)
    roc(session, account, D3, "1")
    stock_dividend(
        session, account, D3, "1", reported_value_amount="1", reported_value_currency="USD"
    )
    session.expire_all()

    with statements(session) as more:
        found = positions(session, TODAY)

    assert len(more) == len(few)
    assert found[account, SYMBOL].position.quantity == D(16)


def test_a_return_of_capital_gain_converts_at_its_recorded_rate(
    session: Session, account: int
) -> None:
    add_trade(session, account, SYMBOL, Side.BUY, D1, "10", "10", fx="1.3")
    roc(session, account, D2, "130", fx_rate_to_cad="1.4")

    assert held(session, account).realized_cad == D("42.0")


def test_a_return_of_capital_gain_without_a_rate_is_unknown_in_cad(
    session: Session, account: int
) -> None:
    add_trade(session, account, SYMBOL, Side.BUY, D1, "10", "10", fx="1.3")
    roc(session, account, D2, "130")

    assert held(session, account).realized_cad is None


def test_a_closed_cad_position_with_a_return_of_capital_gain_has_its_realized_total(
    session: Session, account: int
) -> None:
    add_trade(session, account, "BRCH_CAD", Side.BUY, D1, "10", "10")
    add_income(session, account, "BRCH_CAD", "RETURN_OF_CAPITAL", D2, currency="CAD", amount="150")
    add_trade(session, account, "BRCH_CAD", Side.SELL, D3, "10", "20")

    found = held(session, account, "BRCH_CAD")

    assert found.position.quantity == 0
    assert found.realized_cad == D(250)


def test_an_activity_without_its_detail_makes_its_position_unknown(
    session: Session, account: int
) -> None:
    buy(session, account)
    for symbol_id, kind in ((SYMBOL, "STOCK_DIVIDEND"), ("BRCH_CAD", "TRANSFER_IN")):
        session.add(
            Activity(
                account_id=account,
                symbol_id=symbol_id,
                event_type=kind,
                effective_date=D2,
                same_day_order=1,
                lifecycle_status=Lifecycle.ACTIVE,
                source=Source.MANUAL,
                created_at=datetime.now(UTC),
            )
        )
    session.flush()

    found = positions(session, TODAY)

    assert found[account, SYMBOL].position.quantity is None
    assert found[account, "BRCH_CAD"].position.quantity is None


def _get(client: TestClient, url: str) -> Any:
    response = client.get(url)
    assert response.status_code == 200, response.text
    return response.json()


def test_holdings_show_income_effects_and_trades_show_only_trades(
    session: Session, client: TestClient, account: int
) -> None:
    buy(session, account)
    stock_dividend(
        session, account, D2, "2", reported_value_amount="30", reported_value_currency="USD"
    )
    roc(session, account, D3, "10")
    add_income(session, account, "BRCH_CAD", "STOCK_DIVIDEND", D2, quantity="4")
    session.commit()

    holdings = {row["symbol_id"]: row for row in _get(client, "/api/holdings")["holdings"]}

    assert (holdings[SYMBOL]["quantity"], holdings[SYMBOL]["cost_basis"]) == ("12", "120")
    assert holdings["BRCH_CAD"]["quantity"] == "4"
    assert len(_get(client, "/api/trades")["trades"]) == 1
    assert [row["symbol_id"] for row in _get(client, "/api/trades/symbols")] == [SYMBOL]
