from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.adapters.market.demo import LISTINGS, DemoProvider
from app.db import Base
from app.instruments.registry import ensure_instrument
from app.models import Instrument, Watchlist, WatchlistItem


def _list(session: Session, name: str) -> Watchlist:
    watchlist = Watchlist(name=name)
    session.add(watchlist)
    session.commit()
    return watchlist


def _count(session: Session, model: type[Base], *where: ColumnElement[bool]) -> int:
    return session.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _add(client: TestClient, watchlist: Watchlist, symbol_id: str) -> int:
    url = f"/api/watchlists/{watchlist.id}/items"
    return client.post(url, json={"symbol_id": symbol_id}).status_code


def test_containers_are_returned_oldest_first(session: Session, client: TestClient) -> None:
    for name in ("First", "Second", "Third"):
        _list(session, name)

    assert [w["name"] for w in client.get("/api/watchlists").json()] == [
        "First",
        "Second",
        "Third",
    ]


def test_listing_creates_nothing(session: Session, client: TestClient) -> None:
    assert client.get("/api/watchlists").json() == []
    assert _count(session, Watchlist) == 0


def test_create_returns_the_trimmed_container(client: TestClient) -> None:
    response = client.post("/api/watchlists", json={"name": "  Income  "})

    assert response.status_code == 201
    assert response.json()["name"] == "Income"
    assert response.json()["item_count"] == 0


@pytest.mark.parametrize("name", ["", "   ", "x" * 101, "bad\x00name"])
def test_a_bad_name_is_refused_on_create_and_rename(
    session: Session, client: TestClient, name: str
) -> None:
    watchlist = _list(session, "Keep")

    created = client.post("/api/watchlists", json={"name": name})
    renamed = client.put(f"/api/watchlists/{watchlist.id}", json={"name": name})

    assert created.status_code == renamed.status_code == 422
    assert isinstance(created.json()["detail"], str)


def test_two_containers_may_share_a_name(client: TestClient) -> None:
    assert client.post("/api/watchlists", json={"name": "Ideas"}).status_code == 201
    assert client.post("/api/watchlists", json={"name": "Ideas"}).status_code == 201


def test_rename_changes_only_the_name(session: Session, client: TestClient) -> None:
    watchlist = _list(session, "Old")
    _add(client, watchlist, "MAPL_CAD")

    response = client.put(f"/api/watchlists/{watchlist.id}", json={"name": "New"})

    assert response.status_code == 200
    assert response.json() == {"id": watchlist.id, "name": "New", "item_count": 1}


def test_delete_removes_memberships_but_not_the_instrument(
    session: Session, client: TestClient
) -> None:
    watchlist = _list(session, "Doomed")
    watchlist_id = watchlist.id
    _add(client, watchlist, "MAPL_CAD")

    assert client.delete(f"/api/watchlists/{watchlist_id}").status_code == 204

    assert _count(session, Watchlist, Watchlist.id == watchlist_id) == 0
    assert _count(session, WatchlistItem, WatchlistItem.watchlist_id == watchlist_id) == 0
    assert _count(session, Instrument, Instrument.symbol_id == "MAPL_CAD") == 1


def test_deleting_the_last_container_recreates_nothing(
    session: Session, client: TestClient
) -> None:
    watchlist = _list(session, "Only")

    assert client.delete(f"/api/watchlists/{watchlist.id}").status_code == 204

    assert client.get("/api/watchlists").json() == []
    assert _count(session, Watchlist) == 0


@pytest.mark.parametrize("watchlist_id", [999999, 0, 2**40])
@pytest.mark.parametrize(
    ("method", "suffix", "body"),
    [
        ("GET", "/items", None),
        ("PUT", "", {"name": "Nope"}),
        ("DELETE", "", None),
        ("POST", "/items", {"symbol_id": "MAPL_CAD"}),
        ("DELETE", "/items/MAPL_CAD", None),
    ],
)
def test_an_unknown_container_is_a_404_on_every_route(
    client: TestClient, watchlist_id: int, method: str, suffix: str, body: dict[str, str] | None
) -> None:
    response = client.request(method, f"/api/watchlists/{watchlist_id}{suffix}", json=body)
    assert response.status_code == 404


def test_adding_to_an_unknown_container_has_no_side_effect(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    with patch.object(demo, "lookup", wraps=demo.lookup) as lookup:
        response = client.post("/api/watchlists/999999/items", json={"symbol_id": "MAPL_CAD"})

    assert response.status_code == 404
    lookup.assert_not_called()
    assert _count(session, Instrument) == 0


def test_a_symbol_is_added_to_the_selected_container(session: Session, client: TestClient) -> None:
    watchlist = _list(session, "Income")

    response = client.post(
        f"/api/watchlists/{watchlist.id}/items", json={"symbol_id": " mapl_cad "}
    )

    assert response.status_code == 201
    assert response.json()["symbol_id"] == "MAPL_CAD"
    assert _count(session, WatchlistItem, WatchlistItem.watchlist_id == watchlist.id) == 1


def test_a_duplicate_in_the_same_container_is_refused(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    watchlist = _list(session, "Income")
    _add(client, watchlist, "MAPL_CAD")

    with patch.object(demo, "lookup", wraps=demo.lookup) as lookup:
        response = client.post(
            f"/api/watchlists/{watchlist.id}/items", json={"symbol_id": "MAPL_CAD"}
        )

    assert response.status_code == 409
    assert "this watchlist" in response.json()["detail"].lower()
    lookup.assert_not_called()
    assert _count(session, WatchlistItem) == 1


def test_the_same_symbol_may_live_in_a_second_container(
    session: Session, client: TestClient
) -> None:
    income = _list(session, "Income")
    ideas = _list(session, "Ideas")

    assert _add(client, income, "MAPL_CAD") == 201
    assert _add(client, ideas, "MAPL_CAD") == 201

    assert _count(session, WatchlistItem, WatchlistItem.symbol_id == "MAPL_CAD") == 2
    assert _count(session, Instrument, Instrument.symbol_id == "MAPL_CAD") == 1


def test_removing_from_one_container_leaves_the_other(session: Session, client: TestClient) -> None:
    income = _list(session, "Income")
    ideas = _list(session, "Ideas")
    for watchlist in (income, ideas):
        _add(client, watchlist, "CDAR.B_CAD")

    assert client.delete(f"/api/watchlists/{income.id}/items/CDAR.B_CAD").status_code == 204

    assert _count(session, WatchlistItem, WatchlistItem.watchlist_id == income.id) == 0
    assert _count(session, WatchlistItem, WatchlistItem.watchlist_id == ideas.id) == 1


def test_removing_a_symbol_that_is_not_there_is_a_404(session: Session, client: TestClient) -> None:
    watchlist = _list(session, "Income")
    assert client.delete(f"/api/watchlists/{watchlist.id}/items/MAPL_CAD").status_code == 404


def test_items_are_read_per_container_in_the_order_added(
    session: Session, client: TestClient
) -> None:
    income = _list(session, "Income")
    ideas = _list(session, "Ideas")
    _add(client, income, "OAKU_USD")
    _add(client, income, "BRCH_CAD")
    _add(client, ideas, "ELMW_USD")

    body = client.get(f"/api/watchlists/{income.id}/items").json()

    assert [item["symbol_id"] for item in body] == ["OAKU_USD", "BRCH_CAD"]


def test_the_item_count_reflects_each_container(session: Session, client: TestClient) -> None:
    income = _list(session, "Income")
    _list(session, "Ideas")
    _add(client, income, "OAKU_USD")
    _add(client, income, "BRCH_CAD")

    body = {w["name"]: w["item_count"] for w in client.get("/api/watchlists").json()}

    assert body == {"Income": 2, "Ideas": 0}


def test_an_existing_instrument_is_reused(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    watchlist = _list(session, "Income")
    ensure_instrument(session, demo, LISTINGS["DEMO:MAPL@CAD"])
    session.commit()

    assert _add(client, watchlist, "MAPL_CAD") == 201

    assert _count(session, Instrument) == 1


def test_the_response_exposes_no_registry_or_provider_vocabulary(
    session: Session, client: TestClient
) -> None:
    watchlist = _list(session, "Income")

    response = client.post(f"/api/watchlists/{watchlist.id}/items", json={"symbol_id": "MAPL_CAD"})

    assert set(response.json()) == {
        "symbol_id",
        "symbol",
        "currency",
        "display_name",
        "active",
        "price",
        "change_pct",
        "ttm_paid",
        "ttm_yield",
    }
    assert "DEMO:" not in response.text


@pytest.mark.parametrize(
    "symbol_id",
    ["NOCURRENCY", "_USD", "MAPL_", "MAPL_EUR", "BAD SYMBOL_USD", "A_B_USD", "X\x00_USD"],
)
def test_a_malformed_symbol_id_is_refused(
    session: Session, client: TestClient, demo: DemoProvider, symbol_id: str
) -> None:
    watchlist = _list(session, "Income")

    with patch.object(demo, "lookup", wraps=demo.lookup) as lookup:
        response = client.post(
            f"/api/watchlists/{watchlist.id}/items", json={"symbol_id": symbol_id}
        )

    assert response.status_code == 422
    lookup.assert_not_called()
