from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import Base
from app.instruments.identity import make_symbol_id
from app.models import (
    Account,
    Activity,
    CorporateAction,
    CorporateActionObservation,
    DividendHistory,
    FxRate,
    Instrument,
    Portfolio,
    PriceHistory,
    ProviderSymbol,
    TradeDetail,
    Watchlist,
    WatchlistItem,
)


def _instrument(symbol: str, currency: str) -> Instrument:
    return Instrument(symbol_id=make_symbol_id(symbol, currency), symbol=symbol, currency=currency)


def _bar_row() -> dict[str, object]:
    return {
        "symbol_id": "ABC_USD",
        "date": "2026-03-09",
        "close": Decimal("10.00"),
        "provider": "demo",
    }


def _dividend_row() -> dict[str, object]:
    return {
        "symbol_id": "ABC_USD",
        "ex_date": "2026-03-09",
        "amount": Decimal("0.25"),
        "currency": "USD",
        "provider": "demo",
    }


def test_symbol_id_is_symbol_and_currency(session: Session) -> None:
    session.add(Instrument(symbol_id="ABC.TO_CAD", symbol="ABC", currency="CAD"))
    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("symbol", ["abc", "", " ABC"])
def test_symbol_is_uppercase_and_not_empty(session: Session, symbol: str) -> None:
    session.add(_instrument(symbol, "USD"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_currency_is_usd_or_cad(session: Session) -> None:
    session.add(_instrument("ABC", "EUR"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_a_provider_ticker_belongs_to_one_instrument(session: Session) -> None:
    session.add_all([_instrument("ABC", "USD"), _instrument("ABC", "CAD")])
    session.flush()
    session.add_all(
        [
            ProviderSymbol(provider="demo", symbol_id="ABC_USD", provider_symbol="ABC"),
            ProviderSymbol(provider="other", symbol_id="ABC_CAD", provider_symbol="ABC"),
        ]
    )
    session.flush()

    session.add(ProviderSymbol(provider="demo", symbol_id="ABC_CAD", provider_symbol="ABC"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_a_symbol_is_on_a_watchlist_at_most_once(session: Session) -> None:
    income, growth = Watchlist(name="Income"), Watchlist(name="Growth")
    session.add_all([_instrument("ABC", "USD"), income, growth])
    session.flush()
    session.add_all(
        [
            WatchlistItem(watchlist_id=income.id, symbol_id="ABC_USD"),
            WatchlistItem(watchlist_id=growth.id, symbol_id="ABC_USD"),
        ]
    )
    session.flush()

    session.add(WatchlistItem(watchlist_id=income.id, symbol_id="ABC_USD"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_an_instrument_has_one_bar_per_date(session: Session) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()
    session.execute(insert(PriceHistory).values(_bar_row()))

    with pytest.raises(IntegrityError):
        session.execute(insert(PriceHistory).values(_bar_row()))


@pytest.mark.parametrize(
    "bad",
    [
        {"date": "03/09/2026"},
        {"date": "2026-3-9"},
        {"close": Decimal("0")},
        {"close": Decimal("-1")},
        {"close": Decimal("NaN")},
        {"close": Decimal("Infinity")},
        {"close": None},
    ],
)
def test_a_bar_needs_a_plain_date_and_a_real_close(
    session: Session, bad: dict[str, object]
) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()

    with pytest.raises(IntegrityError):
        session.execute(insert(PriceHistory).values({**_bar_row(), **bad}))


def test_an_instrument_has_one_dividend_per_ex_date(session: Session) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()
    session.execute(insert(DividendHistory).values(_dividend_row()))

    with pytest.raises(IntegrityError):
        session.execute(insert(DividendHistory).values(_dividend_row()))


@pytest.mark.parametrize(
    "bad",
    [
        {"ex_date": "03/09/2026"},
        {"pay_date": "2026-3-30"},
        {"amount": Decimal("0")},
        {"amount": Decimal("-0.25")},
        {"amount": Decimal("NaN")},
        {"amount": Decimal("Infinity")},
        {"amount": None},
        {"currency": "usd"},
        {"currency": "US"},
        {"currency": None},
    ],
)
def test_a_dividend_needs_plain_dates_a_real_amount_and_a_currency_code(
    session: Session, bad: dict[str, object]
) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()

    with pytest.raises(IntegrityError):
        session.execute(insert(DividendHistory).values({**_dividend_row(), **bad}))


def test_deleting_a_watchlist_removes_its_items_but_not_its_instruments(session: Session) -> None:
    watchlist = Watchlist(name="Income")
    session.add_all([_instrument("ABC", "USD"), watchlist])
    session.flush()
    session.add(WatchlistItem(watchlist_id=watchlist.id, symbol_id="ABC_USD"))
    session.flush()

    session.delete(watchlist)
    session.flush()

    assert session.scalars(select(WatchlistItem.id)).all() == []
    assert session.scalars(select(Instrument.symbol_id)).all() == ["ABC_USD"]


def _split_row(**changes: object) -> dict[str, object]:
    return {
        "symbol_id": "ABC_USD",
        "ex_date": "2026-03-09",
        "old_shares": Decimal(1),
        "new_shares": Decimal(4),
        "provider": "demo",
        "disposition": "established",
        "observed_at": datetime.now(UTC),
        **changes,
    }


def _fact_row(**changes: object) -> dict[str, object]:
    return {
        "symbol_id": "ABC_USD",
        "ex_date": "2026-03-09",
        "old_shares": Decimal(1),
        "new_shares": Decimal(4),
        "established_by": None,
        "establishment": "manual",
        "established_at": datetime.now(UTC),
        **changes,
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"ex_date": "2026-3-9"},
        {"old_shares": Decimal(2), "new_shares": Decimal(8)},
        {"old_shares": Decimal(1), "new_shares": Decimal("1.5")},
        {"old_shares": Decimal(1), "new_shares": Decimal(1)},
        {"old_shares": Decimal(0)},
        {"new_shares": Decimal(-4)},
        {"new_shares": Decimal("NaN")},
        {"new_shares": Decimal("Infinity")},
        {"disposition": "pending"},
    ],
)
def test_a_reported_split_is_a_plain_date_and_whole_shares_in_lowest_terms(
    session: Session, bad: dict[str, object]
) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()

    with pytest.raises(IntegrityError):
        session.execute(insert(CorporateActionObservation).values(_split_row(**bad)))


def test_a_provider_reports_a_split_once(session: Session) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()
    session.execute(insert(CorporateActionObservation).values(_split_row()))
    session.execute(insert(CorporateActionObservation).values(_split_row(provider="other")))

    with pytest.raises(IntegrityError):
        session.execute(insert(CorporateActionObservation).values(_split_row()))


@pytest.mark.parametrize(
    "bad",
    [
        {"old_shares": Decimal(2), "new_shares": Decimal(8)},
        {"ex_date": "06/16/2025"},
        {"establishment": "pending"},
        {"establishment": "automatic"},
    ],
)
def test_a_fact_is_whole_shares_in_lowest_terms_and_only_manual_without_a_report(
    session: Session, bad: dict[str, object]
) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()

    with pytest.raises(IntegrityError):
        session.execute(insert(CorporateAction).values(_fact_row(**bad)))


def test_a_fact_entered_by_hand_names_no_report(session: Session) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()
    observation = session.scalar(
        insert(CorporateActionObservation)
        .values(_split_row())
        .returning(CorporateActionObservation.id)
    )
    session.execute(
        insert(CorporateAction).values(
            _fact_row(establishment="automatic", established_by=observation)
        )
    )

    with pytest.raises(IntegrityError):
        session.execute(
            insert(CorporateAction).values(
                _fact_row(ex_date="2026-03-10", established_by=observation)
            )
        )


def test_an_instrument_has_one_fact_per_ex_date(session: Session) -> None:
    session.add(_instrument("ABC", "USD"))
    session.flush()
    session.execute(insert(CorporateAction).values(_fact_row()))

    with pytest.raises(IntegrityError):
        session.execute(
            insert(CorporateAction).values(_fact_row(old_shares=Decimal(1), new_shares=Decimal(2)))
        )


def test_the_models_match_the_migrations(session: Session) -> None:
    context = MigrationContext.configure(session.connection())

    assert compare_metadata(context, Base.metadata) == []


def _activity(session: Session, **values: object) -> Activity:
    if session.get(Instrument, "ABC_USD") is None:
        session.add(_instrument("ABC", "USD"))
        session.flush()
    account = session.scalar(select(Account.id))
    if account is None:
        portfolio = Portfolio(name="Mine")
        session.add(portfolio)
        session.flush()
        session.add(Account(portfolio_id=portfolio.id, name="TFSA"))
        session.flush()
        account = session.scalars(select(Account.id)).one()
    activity = Activity(
        **{
            "account_id": account,
            "symbol_id": "ABC_USD",
            "event_type": "BUY",
            "effective_date": "2026-03-09",
            "same_day_order": 0,
            "lifecycle_status": "active",
            "source": "manual",
            "created_at": datetime.now(UTC),
            **values,
        }
    )
    session.add(activity)
    session.flush()
    return activity


def test_two_active_trades_never_share_an_order(session: Session) -> None:
    _activity(session)
    voided = {"lifecycle_changed_at": datetime.now(UTC), "lifecycle_change_reason": "deleted"}
    _activity(session, lifecycle_status="voided", **voided)

    with pytest.raises(IntegrityError):
        _activity(session)


@pytest.mark.parametrize(
    "values",
    [
        {"lifecycle_status": "voided"},
        {"lifecycle_changed_at": datetime(2026, 3, 9, tzinfo=UTC)},
        {
            "lifecycle_status": "voided",
            "lifecycle_changed_at": datetime(2026, 3, 9, tzinfo=UTC),
            "lifecycle_change_reason": " ",
        },
        {"lifecycle_status": "superseded"},
        {"event_type": "DIVIDEND"},
        {"source": "import"},
        {"same_day_order": -1},
        {"effective_date": "2026-3-9"},
    ],
)
def test_the_database_refuses_a_bad_activity(session: Session, values: dict[str, object]) -> None:
    with pytest.raises(IntegrityError):
        _activity(session, **values)


@pytest.mark.parametrize(
    "values",
    [
        {"event_type": "SELL"},
        {"quantity": Decimal(0)},
        {"net_proceeds": Decimal(10)},
        {"unit_price": Decimal(-1)},
        {"commission": Decimal("NaN")},
        {"fx_rate_to_cad": Decimal("1.3")},
        {"fx_rate_source": "market"},
        {"fx_rate_to_cad": Decimal(0), "fx_rate_source": "market"},
        {"fx_rate_to_cad": Decimal(1), "fx_rate_source": "guessed"},
    ],
)
def test_the_database_refuses_a_bad_trade_detail(
    session: Session, values: dict[str, object]
) -> None:
    activity = _activity(session)
    session.add(
        TradeDetail(
            **{
                "activity_id": activity.id,
                "event_type": "BUY",
                "quantity": Decimal(1),
                "total_cost": Decimal(10),
                **values,
            }
        )
    )
    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize("name", ["", " TFSA", "x" * 101])
def test_names_are_trimmed_and_short(session: Session, name: str) -> None:
    session.add(Portfolio(name=name))
    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "values",
    [
        {"pair": "USDCAD"},
        {"date": "2026-3-9"},
        {"close": Decimal(0)},
        {"close": Decimal("Infinity")},
    ],
)
def test_the_database_refuses_a_bad_fx_rate(session: Session, values: dict[str, object]) -> None:
    rate = {"pair": "USD_CAD", "date": "2026-03-09", "close": Decimal("1.35"), "provider": "demo"}
    session.add(FxRate(**{**rate, **values}))
    with pytest.raises(IntegrityError):
        session.flush()
