from decimal import Decimal
from unittest.mock import MagicMock, patch

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, MarketProvider, ProviderBar
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.instruments.history import HISTORY_START, refresh_history, top_up_history
from app.instruments.identity import split_symbol_id
from app.instruments.registry import ensure_instrument
from app.models import Instrument, PriceHistory, Quote

TODAY = "2026-03-10"
MAPL = "DEMO:MAPL@USD"
BRCH = "DEMO:BRCH@CAD"


class OtherProvider(DemoProvider):
    key = "other"


class NoHistoryProvider(DemoProvider):
    lacks = frozenset({Capability.HISTORY})


def _bar(day: str, close: str = "10.00") -> ProviderBar:
    return ProviderBar(date=day, close=Decimal(close))


def _add(session: Session, *symbol_ids: str) -> None:
    for symbol_id in symbol_ids:
        symbol, currency = split_symbol_id(symbol_id)
        session.add(Instrument(symbol_id=symbol_id, symbol=symbol, currency=currency))
    session.flush()


def _top_up(session: Session, provider: MarketProvider, bars: list[ProviderBar]) -> MagicMock:
    with patch.object(provider, "history", return_value=bars) as history:
        top_up_history(session, provider, "MAPL_USD", MAPL, TODAY)
    return history


def _stored(session: Session) -> dict[str, tuple[Decimal, str]]:
    rows = session.execute(
        select(PriceHistory.date, PriceHistory.close, PriceHistory.provider).where(
            PriceHistory.symbol_id == "MAPL_USD"
        )
    )
    return {day: (close, provider) for day, close, provider in rows}


def test_the_first_top_up_starts_at_the_beginning(session: Session) -> None:
    _add(session, "MAPL_USD")

    history = _top_up(session, DemoProvider(), [_bar("2026-03-09")])

    history.assert_called_once_with(MAPL, HISTORY_START, TODAY)


def test_a_later_top_up_fetches_the_latest_bar_again_and_corrects_it(session: Session) -> None:
    _add(session, "MAPL_USD")
    demo = DemoProvider()
    _top_up(session, demo, [_bar("2026-03-06"), _bar("2026-03-09", "10.00")])

    history = _top_up(session, demo, [_bar("2026-03-09", "11.00"), _bar("2026-03-10", "12.00")])

    history.assert_called_once_with(MAPL, "2026-03-09", TODAY)
    assert {day: close for day, (close, _) in _stored(session).items()} == {
        "2026-03-06": Decimal("10.00"),
        "2026-03-09": Decimal("11.00"),
        "2026-03-10": Decimal("12.00"),
    }


def test_an_empty_answer_keeps_the_stored_bars(session: Session) -> None:
    _add(session, "MAPL_USD")
    demo = DemoProvider()
    _top_up(session, demo, [_bar("2026-03-09")])

    _top_up(session, demo, [])

    assert set(_stored(session)) == {"2026-03-09"}


def test_a_failed_symbol_does_not_stop_the_others(session: Session) -> None:
    _add(session, "BRCH_CAD", "MAPL_USD")
    demo = DemoProvider()

    def history(ticker: str, start: str, end: str) -> list[ProviderBar]:
        if ticker == BRCH:
            raise RuntimeError("provider down")
        return [_bar("2026-03-09")]

    with patch.object(demo, "history", side_effect=history):
        stored = refresh_history(session, demo, {BRCH: "BRCH_CAD", MAPL: "MAPL_USD"}, TODAY)

    assert stored == 1
    assert session.scalars(select(PriceHistory.symbol_id)).all() == ["MAPL_USD"]


def test_a_rejected_row_loses_only_its_own_symbol(session: Session) -> None:
    _add(session, "BRCH_CAD", "MAPL_USD")
    demo = DemoProvider()

    def history(ticker: str, start: str, end: str) -> list[ProviderBar]:
        return [_bar("2026-03-09"), _bar("03/10/2026")] if ticker == BRCH else [_bar("2026-03-09")]

    with patch.object(demo, "history", side_effect=history):
        refresh_history(session, demo, {BRCH: "BRCH_CAD", MAPL: "MAPL_USD"}, TODAY)

    assert session.scalars(select(PriceHistory.symbol_id)).all() == ["MAPL_USD"]


def test_a_new_provider_replaces_the_old_series(session: Session) -> None:
    _add(session, "MAPL_USD")
    _top_up(session, DemoProvider(), [_bar("2026-03-06"), _bar("2026-03-09")])
    other = OtherProvider()

    history = _top_up(session, other, [_bar("2026-03-09", "20.00")])

    history.assert_called_once_with(MAPL, HISTORY_START, TODAY)
    assert _stored(session) == {"2026-03-09": (Decimal("20.00"), "other")}


def test_a_new_provider_with_nothing_leaves_the_old_series(session: Session) -> None:
    _add(session, "MAPL_USD")
    _top_up(session, DemoProvider(), [_bar("2026-03-09")])

    _top_up(session, OtherProvider(), [])

    assert _stored(session) == {"2026-03-09": (Decimal("10.00"), "demo")}


def test_a_provider_without_history_is_skipped(session: Session) -> None:
    _add(session, "MAPL_USD")

    history = _top_up(session, NoHistoryProvider(), [_bar("2026-03-09")])

    history.assert_not_called()
    assert _stored(session) == {}


def test_a_bar_without_a_usable_close_is_left_out(session: Session) -> None:
    _add(session, "MAPL_USD")

    _top_up(
        session,
        DemoProvider(),
        [_bar("2026-03-05", "NaN"), _bar("2026-03-06", "0"), _bar("2026-03-09")],
    )

    assert set(_stored(session)) == {"2026-03-09"}


def test_an_unusable_optional_price_is_unknown(session: Session) -> None:
    _add(session, "MAPL_USD")
    bar = ProviderBar(
        date="2026-03-09",
        close=Decimal("10.00"),
        open=Decimal("NaN"),
        high=Decimal("Infinity"),
        low=Decimal("0"),
        adj_close=Decimal("9.50"),
    )

    _top_up(session, DemoProvider(), [bar])

    row = session.get_one(PriceHistory, ("MAPL_USD", "2026-03-09"))
    assert (row.open, row.high, row.low) == (None, None, None)
    assert row.adj_close == Decimal("9.50")


def test_a_repeated_date_keeps_the_last_bar(session: Session) -> None:
    _add(session, "MAPL_USD")

    _top_up(session, DemoProvider(), [_bar("2026-03-09", "10.00"), _bar("2026-03-09", "11.00")])

    assert _stored(session) == {"2026-03-09": (Decimal("11.00"), "demo")}


def test_a_new_instrument_gets_its_full_history(session: Session) -> None:
    ensure_instrument(session, DemoProvider(), LISTINGS[MAPL])

    count = session.scalar(select(func.count()).select_from(PriceHistory))
    assert count is not None
    assert count > 1000
    earliest = session.scalar(select(func.min(PriceHistory.date)))
    assert earliest is not None and earliest >= HISTORY_START


def test_an_existing_instrument_does_not_fetch_history_again(session: Session) -> None:
    demo = DemoProvider()
    with patch.object(demo, "history", wraps=demo.history) as history:
        for _ in range(3):
            ensure_instrument(session, demo, LISTINGS[MAPL])

    assert history.call_count == 1


def test_a_failed_first_history_keeps_the_instrument_and_quote(session: Session) -> None:
    demo = DemoProvider()
    with patch.object(demo, "history", side_effect=RuntimeError("provider down")):
        ensure_instrument(session, demo, LISTINGS[MAPL])

    assert session.get(Instrument, "MAPL_USD") is not None
    assert session.get_one(Quote, "MAPL_USD").price is not None
    assert _stored(session) == {}
