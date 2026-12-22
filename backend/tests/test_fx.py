from contextlib import nullcontext
from decimal import Decimal
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, ProviderFxRate
from app.adapters.market.demo import DemoProvider
from app.instruments.fx import USD_CAD, latest_rate, rate_on, store_fx
from app.instruments.history import HISTORY_START
from app.models import FxRate
from app.worker.main import refresh_fx
from tests.helpers import add_usd_cad

FRIDAY, SATURDAY, MONDAY = "2026-03-06", "2026-03-07", "2026-03-09"


def _stored(session: Session) -> dict[str, Decimal]:
    return dict(session.execute(select(FxRate.date, FxRate.close)).all())


def test_the_first_store_fetches_everything_and_later_ones_from_the_latest(
    session: Session, demo: DemoProvider
) -> None:
    with patch.object(demo, "fx_rates", wraps=demo.fx_rates) as fx_rates:
        assert store_fx(session, demo, "2010-01-08") == 6
        store_fx(session, demo, "2010-01-12")

    assert [call.args for call in fx_rates.call_args_list] == [
        ("USD", "CAD", HISTORY_START, "2010-01-08"),
        ("USD", "CAD", "2010-01-08", "2010-01-12"),
    ]
    assert len(_stored(session)) == 8


def test_a_provider_without_fx_is_never_asked(session: Session, demo: DemoProvider) -> None:
    with (
        patch.object(demo, "lacks", frozenset({Capability.FX})),
        patch.object(demo, "fx_rates", side_effect=AssertionError),
    ):
        assert store_fx(session, demo, FRIDAY) == 0
        assert rate_on(session, demo, "USD", FRIDAY, FRIDAY) is None


def test_a_day_without_a_close_takes_the_latest_before_it(
    session: Session, demo: DemoProvider
) -> None:
    add_usd_cad(session, FRIDAY, "1.35")
    add_usd_cad(session, MONDAY, "1.36")

    with patch.object(demo, "fx_rates", side_effect=AssertionError):
        assert rate_on(session, demo, "USD", SATURDAY, MONDAY) == Decimal("1.35")


def test_a_first_lookup_fetches_everything(session: Session, demo: DemoProvider) -> None:
    with patch.object(demo, "fx_rates", wraps=demo.fx_rates) as fx_rates:
        rate = rate_on(session, demo, "USD", SATURDAY, MONDAY)

    assert fx_rates.call_args.args == ("USD", "CAD", HISTORY_START, MONDAY)
    assert rate == _stored(session)[FRIDAY]


def test_closes_that_stop_before_the_day_are_brought_up_to_date_without_a_gap(
    session: Session, demo: DemoProvider
) -> None:
    add_usd_cad(session, "2026-03-02", "1.20")

    rate = rate_on(session, demo, "USD", FRIDAY, MONDAY)

    stored = _stored(session)
    assert rate == stored[FRIDAY]
    assert sorted(stored) == [
        "2026-03-02",
        "2026-03-03",
        "2026-03-04",
        "2026-03-05",
        FRIDAY,
        MONDAY,
    ]


def test_the_latest_stored_close_is_fetched_again_before_it_is_used(
    session: Session, demo: DemoProvider
) -> None:
    add_usd_cad(session, MONDAY, "1.20")

    rate = rate_on(session, demo, "USD", MONDAY, MONDAY)

    assert rate == _stored(session)[MONDAY]
    assert rate != Decimal("1.20")


def test_another_providers_closes_are_never_used_and_are_replaced(
    session: Session, demo: DemoProvider
) -> None:
    session.add(FxRate(pair=USD_CAD, date=FRIDAY, close=Decimal("9.99"), provider="other"))
    session.flush()

    with patch.object(demo, "fx_rates", return_value=[]):
        assert rate_on(session, demo, "USD", FRIDAY, MONDAY) is None
    with patch.object(demo, "fx_rates", wraps=demo.fx_rates) as fx_rates:
        rate = rate_on(session, demo, "USD", FRIDAY, MONDAY)

    assert fx_rates.call_args.args[2] == HISTORY_START
    assert set(session.scalars(select(FxRate.provider))) == {demo.key}
    assert rate == _stored(session)[FRIDAY]


def test_without_a_close_from_the_week_before_the_rate_is_unknown(
    session: Session, demo: DemoProvider
) -> None:
    add_usd_cad(session, "2026-02-27", "1.20")

    with patch.object(demo, "fx_rates", side_effect=ConnectionError):
        assert rate_on(session, demo, "USD", MONDAY, MONDAY) is None
    with patch.object(demo, "fx_rates", return_value=[]):
        assert rate_on(session, demo, "USD", MONDAY, MONDAY) is None


def test_a_provider_failure_leaves_the_rate_unknown(session: Session, demo: DemoProvider) -> None:
    with patch.object(demo, "fx_rates", side_effect=ConnectionError):
        assert rate_on(session, demo, "USD", FRIDAY, FRIDAY) is None

    assert _stored(session) == {}


def test_an_unusable_close_is_never_stored(session: Session, demo: DemoProvider) -> None:
    closes = [ProviderFxRate(FRIDAY, Decimal("NaN")), ProviderFxRate(MONDAY, Decimal(0))]
    with patch.object(demo, "fx_rates", return_value=closes):
        assert rate_on(session, demo, "USD", MONDAY, MONDAY) is None

    assert _stored(session) == {}


def test_the_latest_rate_is_the_newest_close(session: Session) -> None:
    assert latest_rate(session) is None
    add_usd_cad(session, MONDAY, "1.36")
    add_usd_cad(session, FRIDAY, "1.35")

    assert latest_rate(session) == Decimal("1.36")


def test_the_worker_stores_fx(session: Session, demo: DemoProvider) -> None:
    with patch("app.worker.main.SessionLocal") as factory:
        factory.begin.return_value = nullcontext(session)
        refresh_fx(demo)

    assert latest_rate(session) is not None


def test_a_cad_rate_is_one(session: Session, demo: DemoProvider) -> None:
    with patch.object(demo, "fx_rates", side_effect=AssertionError):
        assert rate_on(session, demo, "CAD", MONDAY, MONDAY) == Decimal(1)
