from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, ProviderProfile
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.profiles import store_profile
from app.instruments.registry import ensure_instrument
from app.models import InstrumentProfile
from tests.helpers import MAPL, TODAY, add_instruments

SPARSE = ProviderProfile(sector="Energy")


def _store(session: Session, demo: DemoProvider, profile: ProviderProfile | None) -> int:
    with patch.object(demo, "profile", return_value=profile):
        return store_profile(session, demo, "MAPL_USD", MAPL, TODAY)


def _stored(session: Session) -> InstrumentProfile:
    return session.scalars(
        select(InstrumentProfile).execution_options(populate_existing=True)
    ).one()


@pytest.fixture
def mapl(session: Session) -> None:
    add_instruments(session, "MAPL_USD")


@pytest.mark.usefixtures("mapl")
def test_a_profile_is_stored_with_its_provider(session: Session, demo: DemoProvider) -> None:
    assert store_profile(session, demo, "MAPL_USD", MAPL, TODAY) == 1

    stored = _stored(session)
    assert (stored.exchange, stored.sector, stored.provider) == ("NYSE", "Energy", "demo")
    assert stored.expense_ratio is None


@pytest.mark.usefixtures("mapl")
def test_a_sparse_answer_never_erases_what_is_stored(session: Session, demo: DemoProvider) -> None:
    _store(session, demo, ProviderProfile(exchange="NYSE", description="Pipes."))

    assert _store(session, demo, SPARSE) == 1

    stored = _stored(session)
    assert (stored.exchange, stored.sector, stored.description) == ("NYSE", "Energy", "Pipes.")
    assert session.scalar(select(func.count()).select_from(InstrumentProfile)) == 1


@pytest.mark.usefixtures("mapl")
def test_unusable_values_count_as_unknown(session: Session, demo: DemoProvider) -> None:
    bad = ProviderProfile(
        exchange="  ",
        sector=" Energy ",
        expense_ratio=Decimal("1.5"),
        inception_date="2012-13-01",
        website="ftp://example.com",
    )

    _store(session, demo, bad)

    stored = _stored(session)
    assert stored.sector == "Energy"
    assert (stored.exchange, stored.expense_ratio, stored.inception_date, stored.website) == (
        None,
        None,
        None,
        None,
    )


@pytest.mark.usefixtures("mapl")
@pytest.mark.parametrize("profile", [None, ProviderProfile(), ProviderProfile(exchange=" ")])
def test_an_empty_answer_stores_nothing(
    session: Session, demo: DemoProvider, profile: ProviderProfile | None
) -> None:
    assert _store(session, demo, profile) == 0

    assert session.scalars(select(InstrumentProfile)).all() == []


@pytest.mark.usefixtures("mapl")
def test_a_provider_without_profiles_is_never_asked(session: Session, demo: DemoProvider) -> None:
    with (
        patch.object(demo, "lacks", frozenset({Capability.PROFILE})),
        patch.object(demo, "profile", side_effect=AssertionError),
    ):
        assert store_profile(session, demo, "MAPL_USD", MAPL, TODAY) == 0


def test_a_new_instrument_gets_its_profile(session: Session, demo: DemoProvider) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:SPRC@CAD"])

    stored = _stored(session)
    assert (stored.asset_type, stored.fund_family, stored.expense_ratio) == (
        "ETF",
        "Spruce Funds",
        Decimal("0.0055"),
    )


def test_a_failed_profile_keeps_the_new_instrument(session: Session, demo: DemoProvider) -> None:
    with patch.object(demo, "profile", side_effect=ConnectionError):
        assert ensure_instrument(session, demo, LISTINGS[MAPL]) == "MAPL_USD"

    assert session.scalars(select(InstrumentProfile)).all() == []


@pytest.mark.usefixtures("mapl")
@pytest.mark.parametrize(
    "values",
    [
        {"symbol_id": "NOPE_USD"},
        {"symbol_id": "MAPL_USD", "inception_date": "2012-5-14"},
        {"symbol_id": "MAPL_USD", "expense_ratio": Decimal(1)},
        {"symbol_id": "MAPL_USD", "expense_ratio": Decimal("-0.01")},
    ],
)
def test_the_database_refuses_a_bad_profile(session: Session, values: dict[str, object]) -> None:
    session.add(InstrumentProfile(provider="demo", **values))
    with pytest.raises(IntegrityError):
        session.flush()


def test_the_symbol_page_reads_the_profile(
    session: Session, client: TestClient, demo: DemoProvider
) -> None:
    ensure_instrument(session, demo, LISTINGS["DEMO:SPRC@CAD"])

    body = client.get("/api/market/instruments/sprc_cad").json()

    assert body["display_name"] == "Spruce Energy Income Fund"
    assert body["active"] is True
    assert body["profile"] == {
        "exchange": "TSX",
        "asset_type": "ETF",
        "sector": None,
        "industry": None,
        "category": "Energy Equity",
        "fund_family": "Spruce Funds",
        "expense_ratio": "0.0055",
        "inception_date": "2012-05-14",
        "website": None,
        "description": "A made-up fund that holds energy producers and pays monthly.",
    }


@pytest.mark.usefixtures("mapl")
def test_an_instrument_without_a_profile_reads_as_null(client: TestClient) -> None:
    response = client.get("/api/market/instruments/MAPL_USD")

    assert response.status_code == 200
    assert response.json()["profile"] is None
