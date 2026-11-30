from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, MarketProvider, ProviderDividend
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.dividends import store_dividends
from app.instruments.history import HISTORY_START
from app.instruments.registry import ensure_instrument, refresh_each
from app.models import DividendHistory, Instrument
from tests.helpers import BRCH, MAPL, TARGETS, TODAY, OtherProvider, add_instruments


class NoDividendsProvider(DemoProvider):
    lacks = frozenset({Capability.DIVIDENDS})


def _paid(ex_date: str, amount: str = "0.25", currency: str = "USD") -> ProviderDividend:
    return ProviderDividend(ex_date=ex_date, amount=Decimal(amount), currency=currency)


def _store(session: Session, provider: MarketProvider, paid: list[ProviderDividend]) -> MagicMock:
    with patch.object(provider, "dividends", return_value=paid) as dividends:
        store_dividends(session, provider, "MAPL_USD", MAPL, TODAY)
    return dividends


def _stored(session: Session) -> dict[str, tuple[Decimal, str, str]]:
    rows = session.execute(
        select(
            DividendHistory.ex_date,
            DividendHistory.amount,
            DividendHistory.currency,
            DividendHistory.provider,
        ).where(DividendHistory.symbol_id == "MAPL_USD")
    )
    return {ex_date: (amount, currency, provider) for ex_date, amount, currency, provider in rows}


def test_every_fetch_asks_for_the_whole_series(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    _store(session, demo, [_paid("2026-02-13")])

    dividends = _store(session, demo, [_paid("2026-02-13")])

    dividends.assert_called_once_with(MAPL, HISTORY_START, TODAY)


def test_a_refetch_overwrites_the_providers_own_amount(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    _store(session, demo, [_paid("2026-02-13", "0.25")])

    _store(session, demo, [_paid("2026-02-13", "0.125", "CAD")])

    assert _stored(session) == {"2026-02-13": (Decimal("0.125"), "CAD", "demo")}


def test_a_new_ex_date_is_added_and_an_earlier_one_kept(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    _store(session, demo, [_paid("2025-11-14")])

    _store(session, demo, [_paid("2026-02-13")])

    assert set(_stored(session)) == {"2025-11-14", "2026-02-13"}


def test_a_moved_ex_date_replaces_the_old_one(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    _store(session, demo, [_paid("2025-08-15"), _paid("2025-11-14"), _paid("2026-02-13")])

    _store(session, demo, [_paid("2025-11-13"), _paid("2026-02-13")])

    assert set(_stored(session)) == {"2025-08-15", "2025-11-13", "2026-02-13"}


def test_an_ex_date_outside_the_window_is_left_out(session: Session) -> None:
    add_instruments(session, "MAPL_USD")

    _store(session, DemoProvider(), [_paid("2009-12-15"), _paid("2026-02-13"), _paid("2026-05-15")])

    assert set(_stored(session)) == {"2026-02-13"}


def test_an_empty_answer_keeps_the_stored_dividends(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    _store(session, demo, [_paid("2026-02-13")])

    _store(session, demo, [])

    assert set(_stored(session)) == {"2026-02-13"}


def test_a_new_provider_replaces_the_old_series(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    _store(session, DemoProvider(), [_paid("2025-11-14"), _paid("2026-02-13", "0.25")])

    _store(session, OtherProvider(), [_paid("2026-02-13", "0.24")])

    assert _stored(session) == {"2026-02-13": (Decimal("0.24"), "USD", "other")}


def test_a_new_provider_with_nothing_leaves_the_old_series(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    _store(session, DemoProvider(), [_paid("2026-02-13")])

    _store(session, OtherProvider(), [])

    assert _stored(session) == {"2026-02-13": (Decimal("0.25"), "USD", "demo")}


def test_a_provider_without_dividends_is_skipped(session: Session) -> None:
    add_instruments(session, "MAPL_USD")

    dividends = _store(session, NoDividendsProvider(), [_paid("2026-02-13")])

    dividends.assert_not_called()
    assert _stored(session) == {}


def test_an_unusable_amount_is_left_out(session: Session) -> None:
    add_instruments(session, "MAPL_USD")

    _store(
        session,
        DemoProvider(),
        [
            _paid("2025-05-15", "NaN"),
            _paid("2025-08-14", "0"),
            _paid("2025-11-14", "-0.25"),
            _paid("2026-02-13"),
        ],
    )

    assert set(_stored(session)) == {"2026-02-13"}


@pytest.mark.parametrize("unusable", ["2025-08-15", "2025-11-14", "2026-02-13"])
def test_an_unusable_amount_keeps_the_stored_one(session: Session, unusable: str) -> None:
    add_instruments(session, "MAPL_USD")
    demo = DemoProvider()
    days = ("2025-08-15", "2025-11-14", "2026-02-13")
    _store(session, demo, [_paid(day, "0.25") for day in days])

    _store(session, demo, [_paid(day, "NaN" if day == unusable else "0.26") for day in days])

    assert _stored(session) == {
        day: (Decimal("0.25" if day == unusable else "0.26"), "USD", "demo") for day in days
    }


def test_an_unusable_amount_does_not_keep_another_providers(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    _store(session, DemoProvider(), [_paid("2025-11-14"), _paid("2026-02-13")])

    _store(session, OtherProvider(), [_paid("2025-11-14", "NaN"), _paid("2026-02-13", "0.24")])

    assert _stored(session) == {"2026-02-13": (Decimal("0.24"), "USD", "other")}


def test_a_repeated_ex_date_keeps_the_last(session: Session) -> None:
    add_instruments(session, "MAPL_USD")

    _store(session, DemoProvider(), [_paid("2026-02-13", "0.25"), _paid("2026-02-13", "0.26")])

    assert _stored(session) == {"2026-02-13": (Decimal("0.26"), "USD", "demo")}


def test_a_failed_symbol_does_not_stop_the_others(session: Session) -> None:
    add_instruments(session, "BRCH_CAD", "MAPL_USD")
    demo = DemoProvider()

    def dividends(ticker: str, start: str, end: str) -> list[ProviderDividend]:
        if ticker == BRCH:
            raise RuntimeError("provider down")
        return [_paid("2026-02-13")]

    with patch.object(demo, "dividends", side_effect=dividends):
        stored = refresh_each(session, demo, TARGETS, store_dividends, "dividends", TODAY)

    assert stored == 1
    assert session.scalars(select(DividendHistory.symbol_id)).all() == ["MAPL_USD"]


@pytest.mark.parametrize(
    "bad",
    [
        _paid("2026-02-14", currency="cad"),
        _paid("2026-02-30", currency="CAD"),
        ProviderDividend("2026-02-14", Decimal("0.25"), "CAD", pay_date="2026-02-31"),
    ],
)
def test_a_rejected_row_loses_only_its_own_symbol(session: Session, bad: ProviderDividend) -> None:
    add_instruments(session, "BRCH_CAD", "MAPL_USD")
    demo = DemoProvider()

    def dividends(ticker: str, start: str, end: str) -> list[ProviderDividend]:
        if ticker == BRCH:
            return [_paid("2026-02-13", currency="CAD"), bad]
        return [_paid("2026-02-13")]

    with patch.object(demo, "dividends", side_effect=dividends):
        refresh_each(session, demo, TARGETS, store_dividends, "dividends", TODAY)

    assert session.scalars(select(DividendHistory.symbol_id)).all() == ["MAPL_USD"]


def test_a_new_instrument_gets_its_dividends(session: Session) -> None:
    ensure_instrument(session, DemoProvider(), LISTINGS[MAPL])

    stored = _stored(session)
    assert len(stored) > 40
    assert min(stored) >= HISTORY_START


def test_a_failed_first_fetch_keeps_the_instrument(session: Session) -> None:
    demo = DemoProvider()
    with patch.object(demo, "dividends", side_effect=RuntimeError("provider down")):
        ensure_instrument(session, demo, LISTINGS[MAPL])

    assert session.get(Instrument, "MAPL_USD") is not None
    assert _stored(session) == {}
