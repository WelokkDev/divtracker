from datetime import UTC, datetime
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.accounting.positions import Side, evaluate
from app.activity.trades import void_trades
from app.models import TradeDetail
from tests.helpers import add_account, add_instruments, add_trade

URL = "/api/trades"


@pytest.fixture
def trades(session: Session) -> dict[str, int]:
    add_instruments(session, "BRCH_CAD", "MAPL_USD")
    tfsa = add_account(session, "TFSA", "Mine")
    rrsp = add_account(session, "RRSP", "Other")
    ids = {
        "brch_buy": add_trade(session, tfsa, "BRCH_CAD", Side.BUY, "2026-01-05", "100", "10"),
        "mapl_buy": add_trade(
            session, rrsp, "MAPL_USD", Side.BUY, "2026-01-06", "10", "20", fx="1.35"
        ),
        "brch_sell": add_trade(session, tfsa, "BRCH_CAD", Side.SELL, "2026-02-02", "50", "15"),
        "mapl_unrated": add_trade(session, rrsp, "MAPL_USD", Side.BUY, "2026-03-02", "5", "21"),
        "tfsa": tfsa,
        "rrsp": rrsp,
    }
    session.execute(
        update(TradeDetail)
        .where(TradeDetail.activity_id == ids["mapl_unrated"])
        .values(fx_rate_to_cad=None, fx_rate_source=None)
    )
    session.commit()
    return ids


def _list(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _ids(client: TestClient, **params: str) -> list[int]:
    return [row["id"] for row in _list(client, **params)["trades"]]


def test_trades_are_newest_first_with_their_economics(
    client: TestClient, trades: dict[str, int]
) -> None:
    body = _list(client)

    assert (body["total"], body["page"], body["page_size"]) == (4, 1, 50)
    assert [row["id"] for row in body["trades"]] == [
        trades["mapl_unrated"],
        trades["brch_sell"],
        trades["mapl_buy"],
        trades["brch_buy"],
    ]
    sell = body["trades"][1]
    assert sell == {
        "id": trades["brch_sell"],
        "trade_date": "2026-02-02",
        "symbol_id": "BRCH_CAD",
        "symbol": "BRCH",
        "currency": "CAD",
        "display_name": None,
        "account_id": trades["tfsa"],
        "account_name": "TFSA",
        "portfolio_name": "Mine",
        "side": "SELL",
        "quantity": "50",
        "price": "15",
        "commission": "0",
        "total_cost": None,
        "net_proceeds": "750",
        "fx_rate_to_cad": "1",
        "realized_pnl": "250",
    }
    assert body["trades"][3]["realized_pnl"] is None


def test_a_rate_is_shown_as_recorded_and_never_made_up(
    client: TestClient, trades: dict[str, int]
) -> None:
    rates = {row["id"]: row["fx_rate_to_cad"] for row in _list(client)["trades"]}

    assert rates[trades["mapl_unrated"]] is None
    assert rates[trades["mapl_buy"]] == "1.35"
    assert rates[trades["brch_buy"]] == "1"


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"from": "2026-01-06", "to": "2026-02-02"}, ["brch_sell", "mapl_buy"]),
        ({"side": "SELL"}, ["brch_sell"]),
        ({"symbols": "mapl_usd"}, ["mapl_unrated", "mapl_buy"]),
        ({"symbols": "BRCH_CAD", "side": "BUY"}, ["brch_buy"]),
    ],
)
def test_filters_narrow_the_list(
    client: TestClient, trades: dict[str, int], params: dict[str, str], expected: list[str]
) -> None:
    assert _ids(client, **params) == [trades[name] for name in expected]


def test_an_account_filter_takes_several_ids(client: TestClient, trades: dict[str, int]) -> None:
    assert len(_ids(client, accounts=str(trades["rrsp"]))) == 2
    assert len(_ids(client, accounts=f"{trades['rrsp']},{trades['tfsa']}")) == 4


def test_sorting_takes_up_to_three_keys(client: TestClient, trades: dict[str, int]) -> None:
    assert _ids(client, sort="symbol:asc,trade_date:desc") == [
        trades["brch_sell"],
        trades["brch_buy"],
        trades["mapl_unrated"],
        trades["mapl_buy"],
    ]
    rates = [row["fx_rate_to_cad"] for row in _list(client, sort="fx_rate_to_cad:desc")["trades"]]
    assert rates[-1] is None


@pytest.mark.parametrize(
    "params",
    [
        {"sort": "realized_pnl:desc"},
        {"sort": "symbol:up"},
        {"sort": "symbol"},
        {"sort": "symbol:asc,side:asc,price:asc,quantity:asc"},
    ],
)
def test_a_sort_it_cannot_apply_is_a_400(
    client: TestClient, trades: dict[str, int], params: dict[str, str]
) -> None:
    assert client.get(URL, params=params).status_code == 400


@pytest.mark.parametrize(
    "params",
    [
        {"page": "0"},
        {"page_size": "9"},
        {"page_size": "201"},
        {"from": "2026-1-1"},
        {"accounts": "one"},
        {"symbols": "BRCH"},
        {"side": "SHORT"},
    ],
)
def test_bad_parameters_are_a_422(
    client: TestClient, trades: dict[str, int], params: dict[str, str]
) -> None:
    assert client.get(URL, params=params).status_code == 422


def test_pages_split_the_list(session: Session, client: TestClient) -> None:
    add_instruments(session, "BRCH_CAD")
    account = add_account(session)
    for day in range(1, 13):
        add_trade(session, account, "BRCH_CAD", Side.BUY, f"2026-01-{day:02}", "1", "10")
    session.commit()

    first, second = _list(client, page_size="10"), _list(client, page_size="10", page="2")

    assert (first["total"], len(first["trades"]), len(second["trades"])) == (12, 10, 2)
    assert second["trades"][-1]["trade_date"] == "2026-01-01"


def test_voided_trades_are_gone_from_the_list_and_the_symbols(
    session: Session, client: TestClient, trades: dict[str, int]
) -> None:
    void_trades(session, [trades["mapl_buy"], trades["mapl_unrated"]], datetime.now(UTC))
    session.commit()

    assert _ids(client) == [trades["brch_sell"], trades["brch_buy"]]
    assert client.get(f"{URL}/symbols").json() == [
        {"symbol_id": "BRCH_CAD", "symbol": "BRCH", "currency": "CAD"}
    ]


def test_each_position_on_a_page_is_walked_once(client: TestClient, trades: dict[str, int]) -> None:
    with patch("app.activity.positions.evaluate", wraps=evaluate) as walked:
        _list(client)

    assert walked.call_count == 2
