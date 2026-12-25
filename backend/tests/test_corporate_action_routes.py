from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, ProviderSplit
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.corporate_actions import record_splits
from app.instruments.registry import ensure_instrument
from app.models import CorporateAction, CorporateActionObservation, PriceHistory
from tests.helpers import MAPL, TODAY, OtherProvider

URL = "/api/instruments/MAPL_USD/corporate-actions"
SPLIT_DATE = "2025-06-16"


@pytest.fixture
def mapl(session: Session, demo: DemoProvider) -> None:
    """MAPL_USD with its full price history and the demo split as a fact."""
    ensure_instrument(session, demo, LISTINGS[MAPL])


def _actions(client: TestClient) -> dict[str, Any]:
    response = client.get(URL)
    assert response.status_code == 200, response.text
    return response.json()


def _conflict(session: Session) -> int:
    """Another provider reports the demo split as 3-for-1."""
    other = OtherProvider()
    reported = [ProviderSplit(SPLIT_DATE, Decimal(1), Decimal(3))]
    with patch.object(other, "splits", return_value=reported):
        record_splits(session, other, "MAPL_USD", MAPL, TODAY)
    return session.scalars(
        select(CorporateActionObservation.id).where(CorporateActionObservation.provider == "other")
    ).one()


def _enter(client: TestClient, **body: str) -> int:
    split = {"ex_date": "2024-01-08", "old_shares": "1", "new_shares": "4", **body}
    return client.post(URL, json=split).status_code


def _split_ids(session: Session) -> dict[str, int]:
    return dict(session.execute(select(CorporateAction.ex_date, CorporateAction.id)).all())


@pytest.mark.usefixtures("mapl")
def test_a_provider_without_split_data_is_declared(client: TestClient, demo: DemoProvider) -> None:
    assert _actions(client)["provider_reports_splits"]
    with patch.object(demo, "lacks", frozenset({Capability.SPLITS})):
        assert not _actions(client)["provider_reports_splits"]


@pytest.mark.usefixtures("mapl")
def test_the_splits_say_where_they_came_from(session: Session, client: TestClient) -> None:
    _conflict(session)
    assert _enter(client) == 204

    body = _actions(client)

    today = datetime.now(UTC).date().isoformat()
    for row in body["splits"] + body["conflicts"]:
        assert isinstance(row.pop("id"), int)
    assert body["splits"] == [
        {
            "ex_date": SPLIT_DATE,
            "old_shares": "1",
            "new_shares": "2",
            "establishment": "automatic",
            "reported_by": "Demo",
            "recorded_on": today,
        },
        {
            "ex_date": "2024-01-08",
            "old_shares": "1",
            "new_shares": "4",
            "establishment": "manual",
            "reported_by": None,
            "recorded_on": today,
        },
    ]
    assert body["conflicts"] == [
        {
            "ex_date": SPLIT_DATE,
            "old_shares": "1",
            "new_shares": "3",
            "reported_by": "other",
            "reported_on": today,
        }
    ]


def test_an_instrument_with_no_splits_has_none(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:BRCH@CAD"])

    response = client.get("/api/instruments/BRCH_CAD/corporate-actions")

    assert response.json() == {"splits": [], "conflicts": [], "provider_reports_splits": True}


@pytest.mark.parametrize("symbol_id", ["ZZZZ_USD", "MAPL", "MAPL_EUR"])
def test_an_unknown_instrument_is_not_found(client: TestClient, symbol_id: str) -> None:
    response = client.get(f"/api/instruments/{symbol_id}/corporate-actions")
    assert response.status_code == 404


@pytest.mark.usefixtures("mapl")
def test_a_split_entered_by_hand_fetches_the_price_history_again(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    session.execute(
        update(PriceHistory)
        .where(PriceHistory.date < "2024-01-08")
        .values(close=PriceHistory.close * 4)
    )

    assert _enter(client) == 204

    expected = demo.history(MAPL, "2023-12-01", "2024-01-31")
    stored = _closes(session)
    assert {bar.date: stored[bar.date] for bar in expected} == {
        bar.date: bar.close for bar in expected
    }


def _closes(session: Session) -> dict[str, Decimal]:
    rows = session.execute(
        select(PriceHistory.date, PriceHistory.close).where(PriceHistory.symbol_id == "MAPL_USD")
    )
    return dict(rows.all())


@pytest.mark.usefixtures("mapl")
@pytest.mark.parametrize(
    "body",
    [
        {"ex_date": "2024-1-8"},
        {"ex_date": "2999-01-04"},
        {"new_shares": "1"},
        {"old_shares": "0"},
        {"new_shares": "-4"},
        {"new_shares": "NaN"},
        {"new_shares": "four"},
        {"new_shares": "1e200000"},
        {"new_shares": "0.0000001"},
        {"note": "typo"},
    ],
)
def test_a_split_that_cannot_be_entered_is_refused(
    client: TestClient, body: dict[str, str]
) -> None:
    assert _enter(client, **body) == 422


@pytest.mark.usefixtures("mapl")
def test_a_split_on_a_date_that_has_one_is_a_conflict(client: TestClient) -> None:
    assert _enter(client, ex_date=SPLIT_DATE) == 409


def test_entering_a_split_for_an_unknown_instrument_is_not_found(client: TestClient) -> None:
    assert _enter(client) == 404


@pytest.mark.usefixtures("mapl")
def test_a_split_entered_by_hand_can_be_removed(session: Session, client: TestClient) -> None:
    _enter(client)

    response = client.delete(f"{URL}/{_split_ids(session)['2024-01-08']}")

    assert response.status_code == 204
    assert list(_split_ids(session)) == [SPLIT_DATE]


@pytest.mark.usefixtures("mapl")
def test_a_reported_split_cannot_be_removed(session: Session, client: TestClient) -> None:
    response = client.delete(f"{URL}/{_split_ids(session)[SPLIT_DATE]}")
    assert response.status_code == 409


@pytest.mark.usefixtures("mapl")
@pytest.mark.parametrize("split_id", [0, 999999, 2**40])
def test_removing_a_missing_split_is_not_found(client: TestClient, split_id: int) -> None:
    assert client.delete(f"{URL}/{split_id}").status_code == 404


@pytest.mark.usefixtures("mapl")
def test_a_conflict_is_resolved_once(session: Session, client: TestClient) -> None:
    url = f"{URL}/conflicts/{_conflict(session)}"

    first = client.post(url, json={"resolution": "use_reported"})
    again = client.post(url, json={"resolution": "use_reported"})
    other_way = client.post(url, json={"resolution": "keep_current"})

    assert (first.status_code, again.status_code, other_way.status_code) == (204, 204, 409)
    assert _actions(client)["splits"][0]["new_shares"] == "3"
    assert _actions(client)["conflicts"] == []


@pytest.mark.usefixtures("mapl")
@pytest.mark.parametrize(
    "body", [{"resolution": "confirm"}, {"resolution": "keep_current", "note": "x"}, {}]
)
def test_a_resolution_must_be_one_of_the_two(
    session: Session, client: TestClient, body: dict[str, str]
) -> None:
    response = client.post(f"{URL}/conflicts/{_conflict(session)}", json=body)
    assert response.status_code == 422


@pytest.mark.usefixtures("mapl")
def test_resolving_a_missing_report_is_not_found(session: Session, client: TestClient) -> None:
    missing = _conflict(session) + 1
    response = client.post(f"{URL}/conflicts/{missing}", json={"resolution": "keep_current"})
    assert response.status_code == 404
