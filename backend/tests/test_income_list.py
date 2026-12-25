from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.activity.writer import void
from app.models import Activity
from app.models.activity import Lifecycle, Source
from tests.helpers import add_account, add_income, add_instruments, statements

URL = "/api/income"
SYMBOL = "MAPL_USD"


@pytest.fixture
def account(session: Session) -> int:
    add_instruments(session, SYMBOL, "BRCH_CAD")
    return add_account(session)


def listed(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def subtotal(body: dict[str, Any], category: str, metric: str, scope: str) -> dict[str, Any]:
    [found] = [
        row
        for row in body["summary"]["subtotals"]
        if (row["category"], row["metric"], row["scope"]) == (category, metric, scope)
    ]
    return found


def dividend(session: Session, account: int, day: str, **facts: str) -> int:
    return add_income(session, account, SYMBOL, "DIVIDEND", day, **{"currency": "USD", **facts})


def test_every_type_is_listed_newest_first(
    session: Session, client: TestClient, account: int
) -> None:
    ids = [
        dividend(session, account, "2026-01-02", gross_amount="1"),
        add_income(
            session, account, SYMBOL, "DISTRIBUTION", "2026-01-03", currency="USD", net_amount="1"
        ),
        add_income(
            session, account, SYMBOL, "RETURN_OF_CAPITAL", "2026-01-04", currency="USD", amount="1"
        ),
        add_income(session, account, SYMBOL, "STOCK_DIVIDEND", "2026-01-05", quantity="1"),
        add_income(
            session,
            account,
            SYMBOL,
            "PAYMENT_IN_LIEU",
            "2026-01-06",
            currency="USD",
            gross_amount="1",
        ),
        add_income(session, account, None, "INTEREST", "2026-01-07", currency="CAD", amount="1"),
        add_income(
            session, account, SYMBOL, "OTHER_INCOME", "2026-01-08", currency="USD", amount="1"
        ),
    ]

    items = listed(client)["items"]

    assert [item["id"] for item in items] == ids[::-1]
    assert [item["event_type"] for item in items][::-1] == [
        "DIVIDEND",
        "DISTRIBUTION",
        "RETURN_OF_CAPITAL",
        "STOCK_DIVIDEND",
        "PAYMENT_IN_LIEU",
        "INTEREST",
        "OTHER_INCOME",
    ]
    interest = items[1]
    assert (interest["security"], interest["amount"]["value"]) == (None, "1")
    assert items[3]["quantity"] == "1"


def test_a_known_zero_differs_from_unknown_and_decimals_stay_exact(
    session: Session, client: TestClient, account: int
) -> None:
    dividend(
        session,
        account,
        "2026-01-02",
        gross_amount="12.50",
        withholding_tax_amount="0",
        withholding_tax_currency="USD",
    )
    dividend(session, account, "2026-01-03", gross_amount="0.10")

    body = listed(client)
    zero, unknown = body["items"][1], body["items"][0]

    assert zero["withholding"] == {"value": "0", "currency": "USD", "derived": False}
    assert zero["net"] == {"value": "12.50", "currency": "USD", "derived": True}
    assert (unknown["withholding"], unknown["net"]) == (None, None)
    gross = subtotal(body, "cash_distribution", "gross", "USD")
    assert (gross["total"], gross["known_sum"], gross["event_count"]) == ("12.60", "12.60", 2)
    net = subtotal(body, "cash_distribution", "net", "USD")
    assert (net["total"], net["known_sum"], net["unknown_count"], net["derived_count"]) == (
        None,
        "12.50",
        1,
        1,
    )


def test_usd_and_cad_are_never_summed_together(
    session: Session, client: TestClient, account: int
) -> None:
    dividend(session, account, "2026-01-02", gross_amount="100")
    add_income(
        session, account, "BRCH_CAD", "DIVIDEND", "2026-01-02", currency="CAD", gross_amount="50"
    )

    body = listed(client)

    assert subtotal(body, "cash_distribution", "gross", "USD")["total"] == "100"
    assert subtotal(body, "cash_distribution", "gross", "CAD")["total"] == "50"
    assert {row["scope"] for row in body["summary"]["subtotals"]} == {"USD", "CAD"}


def test_partial_and_currency_free_unknowns_reach_the_summary(
    session: Session, client: TestClient, account: int
) -> None:
    dividend(
        session,
        account,
        "2026-01-02",
        gross_amount="100",
        withholding_tax_amount="15",
        withholding_tax_currency="USD",
    )
    dividend(session, account, "2026-01-03", gross_amount="50")

    summary = listed(client)["summary"]

    withholding = subtotal({"summary": summary}, "cash_distribution", "withholding", "USD")
    assert (
        withholding["total"],
        withholding["known_sum"],
        withholding["unscoped_unknown_count"],
    ) == (
        None,
        "15",
        1,
    )
    [coverage] = [
        row
        for row in summary["coverage"]
        if (row["category"], row["metric"]) == ("cash_distribution", "withholding")
    ]
    assert (coverage["event_count"], coverage["known_count"], coverage["scopes"]) == (2, 1, ["USD"])
    assert (summary["event_count"], summary["inconsistent_count"]) == (2, 0)


def test_no_income_is_no_rows_rather_than_zero_income(client: TestClient, account: int) -> None:
    assert listed(client) == {
        "items": [],
        "summary": {"event_count": 0, "inconsistent_count": 0, "subtotals": [], "coverage": []},
    }


def test_dates_filter_inclusively(session: Session, client: TestClient, account: int) -> None:
    for day in ("2026-01-31", "2026-02-01", "2026-02-28", "2026-03-01"):
        dividend(session, account, day, gross_amount="1")

    body = listed(client, **{"from": "2026-02-01", "to": "2026-02-28"})

    assert [item["date"] for item in body["items"]] == ["2026-02-28", "2026-02-01"]
    assert body["summary"]["event_count"] == 2


@pytest.mark.parametrize(
    "params", [{"from": "2026-2-1"}, {"to": "2026-02-01T00:00:00"}, {"accounts": "x"}]
)
def test_a_malformed_filter_is_refused(client: TestClient, params: dict[str, str]) -> None:
    assert client.get(URL, params=params).status_code == 422


def test_accounts_are_never_merged(session: Session, client: TestClient, account: int) -> None:
    other = add_account(session, "RRSP")
    dividend(session, account, "2026-01-02", gross_amount="1")
    dividend(session, other, "2026-01-02", gross_amount="2")

    body = listed(client, accounts=str(account))

    assert [item["account_id"] for item in body["items"]] == [account]
    assert subtotal(body, "cash_distribution", "gross", "USD")["total"] == "1"


def test_voided_income_is_not_listed(session: Session, client: TestClient, account: int) -> None:
    kept = dividend(session, account, "2026-01-02", gross_amount="1")
    voided = dividend(session, account, "2026-01-02", gross_amount="2")
    void(session, [voided], ["DIVIDEND"], datetime.now(UTC))

    body = listed(client)

    assert [item["id"] for item in body["items"]] == [kept]
    assert subtotal(body, "cash_distribution", "gross", "USD")["total"] == "1"


def test_income_without_its_detail_fails_the_whole_read(
    session: Session, client: TestClient, account: int
) -> None:
    dividend(session, account, "2026-01-02", gross_amount="1")
    session.add(
        Activity(
            account_id=account,
            symbol_id=SYMBOL,
            event_type="DIVIDEND",
            effective_date="2026-01-03",
            same_day_order=0,
            lifecycle_status=Lifecycle.ACTIVE,
            source=Source.MANUAL,
            created_at=datetime.now(UTC),
        )
    )
    session.flush()

    with pytest.raises(RuntimeError, match="no detail"):
        client.get(URL)


def test_the_read_takes_the_same_queries_however_much_income(
    session: Session, client: TestClient, account: int
) -> None:
    dividend(session, account, "2026-01-02", gross_amount="1")
    with statements(session) as few:
        listed(client)
    for amount in ("2", "3", "4"):
        dividend(session, account, "2026-01-03", gross_amount=amount)
        add_income(session, account, None, "INTEREST", "2026-01-04", currency="CAD", amount=amount)
    session.expire_all()

    with statements(session) as more:
        assert len(listed(client)["items"]) == 7

    assert len(more) == len(few)
