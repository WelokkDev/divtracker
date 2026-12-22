from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import UTC, datetime
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch

import pytest
from sqlalchemy import Engine, delete, select, update
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import Resolution, split_terms
from app.adapters.market.base import Capability, MarketProvider, ProviderSplit
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.errors import NotFound, Refused
from app.instruments.corporate_actions import (
    SPLITS_START,
    enter_split,
    record_splits,
    remove_split,
    resolve_conflict,
)
from app.instruments.history import HISTORY_START, top_up_history
from app.instruments.registry import ensure_instrument
from app.models import CorporateAction, CorporateActionObservation, Instrument, PriceHistory
from app.worker.main import refresh_all_series
from tests.helpers import MAPL, TODAY, OtherProvider, add_instruments

DATE = "2020-03-02"
LATER = "2021-05-03"


class NoSplitsProvider(DemoProvider):
    lacks = frozenset({Capability.SPLITS})


def _split(old: str, new: str, ex_date: str = DATE) -> ProviderSplit:
    return ProviderSplit(ex_date, Decimal(old), Decimal(new))


def _record(session: Session, provider: MarketProvider, *splits: ProviderSplit) -> int:
    with patch.object(provider, "splits", return_value=list(splits)):
        return record_splits(session, provider, "MAPL_USD", MAPL, TODAY)


def _enter(session: Session, old: int, new: int, ex_date: str = DATE) -> None:
    enter_split(session, "MAPL_USD", split_terms(ex_date, Decimal(old), Decimal(new)), TODAY)


def _facts(session: Session) -> list[tuple[str, int, int, str]]:
    rows = session.execute(
        select(
            CorporateAction.ex_date,
            CorporateAction.old_shares,
            CorporateAction.new_shares,
            CorporateAction.establishment,
        ).order_by(CorporateAction.ex_date)
    )
    return [(day, int(old), int(new), how) for day, old, new, how in rows]


def _reports(session: Session) -> list[tuple[str, int, int, str, str]]:
    rows = session.execute(
        select(
            CorporateActionObservation.ex_date,
            CorporateActionObservation.old_shares,
            CorporateActionObservation.new_shares,
            CorporateActionObservation.provider,
            CorporateActionObservation.disposition,
        ).order_by(CorporateActionObservation.id)
    )
    return [(day, int(old), int(new), key, where) for day, old, new, key, where in rows]


def _report_id(session: Session, new: int) -> int:
    return session.scalars(
        select(CorporateActionObservation.id).where(CorporateActionObservation.new_shares == new)
    ).one()


def _top_up_start(session: Session, provider: DemoProvider) -> str:
    """The first date the next top-up asks for, with one bar stored on 2026-03-09."""
    session.add(
        PriceHistory(symbol_id="MAPL_USD", date="2026-03-09", close=Decimal(10), provider="demo")
    )
    session.flush()
    with patch.object(provider, "history", return_value=[]) as history:
        top_up_history(session, provider, "MAPL_USD", MAPL, TODAY)
    return history.call_args.args[1]


@pytest.fixture
def demo(session: Session) -> DemoProvider:
    add_instruments(session, "MAPL_USD")
    return DemoProvider()


def test_a_reported_split_establishes_a_fact(session: Session, demo: DemoProvider) -> None:
    assert _record(session, demo, _split("1.0", "4.0")) == 1

    assert _facts(session) == [(DATE, 1, 4, "automatic")]
    assert _reports(session) == [(DATE, 1, 4, "demo", "established")]
    fact = session.scalars(select(CorporateAction)).one()
    assert fact.established_by == _report_id(session, 4)


def test_a_split_older_than_the_price_history_establishes_a_fact(
    session: Session, demo: DemoProvider
) -> None:
    with patch.object(demo, "splits", return_value=[_split("1", "2", "2005-06-15")]) as splits:
        record_splits(session, demo, "MAPL_USD", MAPL, TODAY)

    splits.assert_called_once_with(MAPL, SPLITS_START, TODAY)
    assert _facts(session) == [("2005-06-15", 1, 2, "automatic")]


def test_a_reverse_split_is_stored_in_lowest_terms(session: Session, demo: DemoProvider) -> None:
    _record(session, demo, _split("1.0", "0.1", LATER))

    assert _facts(session) == [(LATER, 10, 1, "automatic")]


def test_a_split_reported_again_is_recorded_once(session: Session, demo: DemoProvider) -> None:
    assert _record(session, demo, _split("1", "4"), _split("1", "4")) == 1

    for _ in range(3):
        assert _record(session, demo, _split("2", "8")) == 0

    assert _facts(session) == [(DATE, 1, 4, "automatic")]
    assert len(_reports(session)) == 1


def test_another_report_of_the_same_ratio_corroborates(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"))

    _record(session, OtherProvider(), _split("0.5", "2.0"))

    assert _facts(session) == [(DATE, 1, 4, "automatic")]
    assert [report[3:] for report in _reports(session)] == [
        ("demo", "established"),
        ("other", "corroborating"),
    ]


def test_a_different_ratio_conflicts_and_the_fact_stands(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"))

    _record(session, demo, _split("1", "5"))

    assert _facts(session) == [(DATE, 1, 4, "automatic")]
    assert _reports(session)[-1] == (DATE, 1, 5, "demo", "unresolved_conflict")


def test_two_ratios_on_one_date_conflict_and_establish_nothing(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"), _split("1", "3"))

    assert _facts(session) == []
    assert {report[4] for report in _reports(session)} == {"unresolved_conflict"}


def test_a_date_holding_a_conflict_establishes_nothing(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"), _split("1", "3"))

    _record(session, demo, _split("1", "2"))

    assert _facts(session) == []
    assert _reports(session)[-1][4] == "unresolved_conflict"


def test_a_kept_conflict_reported_again_changes_nothing(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"))
    _record(session, demo, _split("1", "5"))
    resolve_conflict(session, "MAPL_USD", _report_id(session, 5), Resolution.KEEP_CURRENT)

    assert _record(session, demo, _split("1", "5")) == 0

    assert [report[4] for report in _reports(session)] == ["established", "resolved_kept"]


def test_a_split_that_cannot_be_one_is_skipped(session: Session, demo: DemoProvider) -> None:
    _record(
        session,
        demo,
        _split("1", "1"),
        _split("0", "4"),
        _split("1", "4", "2020-3-2"),
        _split("1", "2", "2026-03-11"),
        _split("1", "2", LATER),
    )

    assert _facts(session) == [(LATER, 1, 2, "automatic")]


def test_a_provider_without_splits_is_skipped(session: Session) -> None:
    add_instruments(session, "MAPL_USD")
    provider = NoSplitsProvider()

    with patch.object(provider, "splits") as splits:
        assert record_splits(session, provider, "MAPL_USD", MAPL, TODAY) == 0

    splits.assert_not_called()


def test_a_failed_answer_writes_nothing(session: Session, demo: DemoProvider) -> None:
    with (
        patch.object(demo, "splits", side_effect=RuntimeError("provider down")),
        pytest.raises(RuntimeError),
    ):
        record_splits(session, demo, "MAPL_USD", MAPL, TODAY)

    assert _reports(session) == []


@pytest.mark.parametrize("by_hand", [False, True])
def test_for_a_week_after_a_split_is_recorded_top_ups_fetch_the_full_series(
    session: Session, demo: DemoProvider, by_hand: bool
) -> None:
    if by_hand:
        _enter(session, 1, 4)
    else:
        _record(session, demo, _split("1", "4"))
    a_week_ago = datetime(2026, 3, 3, tzinfo=UTC)
    session.execute(update(CorporateAction).values(established_at=a_week_ago))
    session.execute(update(CorporateActionObservation).values(observed_at=a_week_ago))

    assert _top_up_start(session, demo) == HISTORY_START


def test_a_week_after_a_split_is_recorded_top_ups_resume(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"))
    earlier = datetime(2026, 3, 2, 23, 59, tzinfo=UTC)
    session.execute(update(CorporateAction).values(established_at=earlier))
    session.execute(update(CorporateActionObservation).values(observed_at=earlier))

    assert _top_up_start(session, demo) == "2026-03-09"


def test_a_new_report_on_an_old_split_fetches_the_full_series(
    session: Session, demo: DemoProvider
) -> None:
    _enter(session, 1, 4)
    session.execute(update(CorporateAction).values(established_at=datetime(2025, 1, 1, tzinfo=UTC)))

    _record(session, demo, _split("1", "4"))

    assert _top_up_start(session, demo) == HISTORY_START


def test_after_a_new_split_the_worker_fetches_the_full_price_history(session: Session) -> None:
    demo = DemoProvider()
    with patch.object(demo, "splits", return_value=[]):
        ensure_instrument(session, demo, LISTINGS[MAPL])
    session.execute(
        update(PriceHistory)
        .where(PriceHistory.date < "2025-06-16")
        .values(close=PriceHistory.close * 2)
    )

    with patch("app.worker.main.SessionLocal", return_value=nullcontext(session)):
        refresh_all_series(demo)

    expected = demo.history(MAPL, HISTORY_START, "2025-06-20")
    stored = dict(
        session.execute(
            select(PriceHistory.date, PriceHistory.close).where(
                PriceHistory.symbol_id == "MAPL_USD", PriceHistory.date <= "2025-06-20"
            )
        ).all()
    )
    assert stored == {bar.date: bar.close for bar in expected}


def test_a_split_entered_by_hand_is_a_manual_fact(session: Session, demo: DemoProvider) -> None:
    _enter(session, 1, 4)

    assert _facts(session) == [(DATE, 1, 4, "manual")]
    assert session.scalars(select(CorporateAction.established_by)).one() is None


def test_a_second_fact_on_a_date_is_refused(session: Session, demo: DemoProvider) -> None:
    _record(session, demo, _split("1", "4"))

    with pytest.raises(Refused):
        _enter(session, 1, 2)


def test_a_split_is_entered_once_it_takes_effect(session: Session, demo: DemoProvider) -> None:
    with pytest.raises(ValueError):
        _enter(session, 1, 2, "2026-03-11")


def test_a_split_entered_by_hand_settles_the_conflicts_on_its_date(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"), _split("1", "3"))

    _enter(session, 1, 4)

    assert [report[2:] for report in _reports(session)] == [
        (3, "demo", "unresolved_conflict"),
        (4, "demo", "corroborating"),
    ]


def test_a_later_report_is_judged_against_a_split_entered_by_hand(
    session: Session, demo: DemoProvider
) -> None:
    _enter(session, 1, 4)
    _enter(session, 1, 20, LATER)

    _record(session, demo, _split("1", "4"), _split("1", "2", LATER))

    assert [report[4] for report in _reports(session)] == ["corroborating", "unresolved_conflict"]
    assert _facts(session) == [(DATE, 1, 4, "manual"), (LATER, 1, 20, "manual")]


def test_a_conflict_with_a_typo_is_fixed_by_using_the_reported_terms(
    session: Session, demo: DemoProvider
) -> None:
    _enter(session, 1, 20)
    _record(session, demo, _split("1", "2"))

    resolve_conflict(session, "MAPL_USD", _report_id(session, 2), Resolution.USE_REPORTED)

    assert _facts(session) == [(DATE, 1, 2, "resolution")]


def test_a_split_entered_by_hand_can_be_removed(session: Session, demo: DemoProvider) -> None:
    _enter(session, 1, 4)
    fact_id = session.scalars(select(CorporateAction.id)).one()

    remove_split(session, "MAPL_USD", fact_id)

    assert _facts(session) == []


def test_a_reported_split_cannot_be_removed(session: Session, demo: DemoProvider) -> None:
    _record(session, demo, _split("1", "4"))

    with pytest.raises(Refused):
        remove_split(session, "MAPL_USD", session.scalars(select(CorporateAction.id)).one())


def test_a_split_entered_by_hand_stays_once_the_provider_reports_it(
    session: Session, demo: DemoProvider
) -> None:
    _enter(session, 1, 4)
    _record(session, demo, _split("1", "4"))

    with pytest.raises(Refused):
        remove_split(session, "MAPL_USD", session.scalars(select(CorporateAction.id)).one())


def test_a_kept_typo_can_still_be_removed_and_entered_again(
    session: Session, demo: DemoProvider
) -> None:
    _enter(session, 1, 20)
    _record(session, demo, _split("1", "2"))
    resolve_conflict(session, "MAPL_USD", _report_id(session, 2), Resolution.KEEP_CURRENT)

    remove_split(session, "MAPL_USD", session.scalars(select(CorporateAction.id)).one())
    _enter(session, 1, 2)

    assert _facts(session) == [(DATE, 1, 2, "manual")]


def test_only_this_instruments_splits_can_be_removed(session: Session, demo: DemoProvider) -> None:
    add_instruments(session, "BRCH_CAD")
    _enter(session, 1, 4)
    fact_id = session.scalars(select(CorporateAction.id)).one()

    for symbol_id, missing in (("BRCH_CAD", fact_id), ("MAPL_USD", fact_id + 1)):
        with pytest.raises(NotFound):
            remove_split(session, symbol_id, missing)


def _conflict(session: Session, demo: DemoProvider) -> int:
    _record(session, demo, _split("1", "4"))
    _record(session, OtherProvider(), _split("1", "5"))
    return _report_id(session, 5)


def test_keeping_the_fact_settles_the_conflict(session: Session, demo: DemoProvider) -> None:
    conflict = _conflict(session, demo)

    resolve_conflict(session, "MAPL_USD", conflict, Resolution.KEEP_CURRENT)

    assert [report[4] for report in _reports(session)] == ["established", "resolved_kept"]
    assert _facts(session) == [(DATE, 1, 4, "automatic")]


def test_using_the_reported_terms_corrects_the_fact_in_place(
    session: Session, demo: DemoProvider
) -> None:
    conflict = _conflict(session, demo)
    fact_id = session.scalars(select(CorporateAction.id)).one()

    resolve_conflict(session, "MAPL_USD", conflict, Resolution.USE_REPORTED)

    fact = session.get_one(CorporateAction, fact_id)
    assert (fact.new_shares, fact.establishment, fact.established_by) == (5, "resolution", conflict)
    assert [report[3:] for report in _reports(session)] == [
        ("demo", "superseded"),
        ("other", "established"),
    ]


def test_asking_again_for_a_resolution_changes_nothing(
    session: Session, demo: DemoProvider
) -> None:
    for resolution in Resolution:
        session.execute(delete(CorporateAction))
        session.execute(delete(CorporateActionObservation))
        conflict = _conflict(session, demo)
        resolve_conflict(session, "MAPL_USD", conflict, resolution)
        before = (_facts(session), _reports(session))

        resolve_conflict(session, "MAPL_USD", conflict, resolution)

        assert (_facts(session), _reports(session)) == before


def test_a_settled_conflict_cannot_be_settled_the_other_way(
    session: Session, demo: DemoProvider
) -> None:
    conflict = _conflict(session, demo)
    resolve_conflict(session, "MAPL_USD", conflict, Resolution.KEEP_CURRENT)

    with pytest.raises(Refused):
        resolve_conflict(session, "MAPL_USD", conflict, Resolution.USE_REPORTED)

    assert _facts(session) == [(DATE, 1, 4, "automatic")]


def test_a_report_that_is_not_a_conflict_cannot_be_kept(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"))

    with pytest.raises(Refused):
        resolve_conflict(session, "MAPL_USD", _report_id(session, 4), Resolution.KEEP_CURRENT)


def test_only_this_instruments_reports_can_be_resolved(
    session: Session, demo: DemoProvider
) -> None:
    add_instruments(session, "BRCH_CAD")
    conflict = _conflict(session, demo)

    for symbol_id, missing in (("BRCH_CAD", conflict), ("MAPL_USD", conflict + 1)):
        with pytest.raises(NotFound):
            resolve_conflict(session, symbol_id, missing, Resolution.KEEP_CURRENT)


def test_using_one_of_two_ratios_on_a_date_establishes_it(
    session: Session, demo: DemoProvider
) -> None:
    _record(session, demo, _split("1", "4"), _split("1", "3"))

    resolve_conflict(session, "MAPL_USD", _report_id(session, 4), Resolution.USE_REPORTED)

    assert _facts(session) == [(DATE, 1, 4, "resolution")]
    assert [report[2:] for report in _reports(session)] == [
        (3, "demo", "unresolved_conflict"),
        (4, "demo", "established"),
    ]


class OneSplit(DemoProvider):
    def splits(self, provider_symbol: str, start: str, end: str) -> list[ProviderSplit]:
        return [_split("1", "4")]


@pytest.fixture
def committed(engine: Engine) -> Iterator[Engine]:
    """MAPL_USD committed, so concurrent sessions see it."""
    with Session(engine) as session:
        add_instruments(session, "MAPL_USD")
        session.commit()
    yield engine
    with Session(engine) as session:
        session.execute(delete(CorporateAction))
        session.execute(delete(CorporateActionObservation))
        session.execute(delete(Instrument).where(Instrument.symbol_id == "MAPL_USD"))
        session.commit()


def _concurrently[T](
    engine: Engine, count: int, work: Callable[[Session, int], T]
) -> list[T | Refused]:
    """Run `work` in `count` sessions at once, each committing, and return what each got."""
    barrier = Barrier(count)

    def run(index: int) -> T | Refused:
        with Session(engine) as session:
            barrier.wait()
            try:
                result = work(session, index)
            except Refused as exc:
                return exc
            session.commit()
            return result

    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, range(count)))


def test_concurrent_answers_record_a_split_once(committed: Engine) -> None:
    def work(session: Session, _: int) -> int:
        return record_splits(session, OneSplit(), "MAPL_USD", MAPL, TODAY)

    assert Counter(_concurrently(committed, 3, work)) == {0: 2, 1: 1}
    with Session(committed) as session:
        assert _facts(session) == [(DATE, 1, 4, "automatic")]
        assert len(_reports(session)) == 1


def test_competing_resolutions_serialize_and_one_wins(committed: Engine) -> None:
    with Session(committed) as session:
        conflict = _conflict(session, DemoProvider())
        session.commit()
    resolutions = list(Resolution)

    def work(session: Session, index: int) -> None:
        resolve_conflict(session, "MAPL_USD", conflict, resolutions[index])

    outcomes = _concurrently(committed, 2, work)

    assert sorted(isinstance(outcome, Refused) for outcome in outcomes) == [False, True]
