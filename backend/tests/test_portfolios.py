import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, Portfolio


def _create(client: TestClient, name: str) -> int:
    response = client.post("/api/portfolios", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_portfolios_list_their_accounts_by_name(client: TestClient) -> None:
    second = _create(client, "Retirement")
    first = _create(client, " Family ")
    for name in ("RRSP", "LIRA"):
        assert (
            client.post(f"/api/portfolios/{second}/accounts", json={"name": name}).status_code
            == 201
        )

    body = client.get("/api/portfolios").json()

    assert [(row["id"], row["name"]) for row in body] == [(first, "Family"), (second, "Retirement")]
    assert [account["name"] for account in body[1]["accounts"]] == ["LIRA", "RRSP"]


def test_two_portfolios_may_share_a_name(client: TestClient) -> None:
    ids = [_create(client, "Mine"), _create(client, "Mine")]

    assert [row["id"] for row in client.get("/api/portfolios").json()] == ids


def test_an_account_name_is_unique_within_its_portfolio(
    session: Session, client: TestClient
) -> None:
    first, second = _create(client, "One"), _create(client, "Two")
    url = f"/api/portfolios/{first}/accounts"
    assert client.post(url, json={"name": "TFSA"}).status_code == 201

    assert client.post(url, json={"name": " TFSA "}).status_code == 409
    assert (
        client.post(f"/api/portfolios/{second}/accounts", json={"name": "TFSA"}).status_code == 201
    )

    assert session.scalar(select(func.count()).select_from(Account)) == 2


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_a_name_is_1_to_100_characters(session: Session, client: TestClient, name: str) -> None:
    portfolio = _create(client, "Mine")

    assert client.post("/api/portfolios", json={"name": name}).status_code == 422
    response = client.post(f"/api/portfolios/{portfolio}/accounts", json={"name": name})
    assert response.status_code == 422

    assert session.scalar(select(func.count()).select_from(Portfolio)) == 1


@pytest.mark.parametrize("portfolio_id", [999999, 0, -1, 2**31])
def test_an_account_needs_a_portfolio(client: TestClient, portfolio_id: int) -> None:
    response = client.post(f"/api/portfolios/{portfolio_id}/accounts", json={"name": "TFSA"})

    assert response.status_code == 404
