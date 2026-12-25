from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields, replace
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app.accounting.income import (
    IncomeAggregate,
    IncomeFacts,
    IncomeResult,
    IncomeType,
    aggregate_income,
    check_income,
    income_result,
)
from app.activity.writer import Scope, record
from app.models import Account, Activity, IncomeDetail, Instrument, Portfolio
from app.models.activity import FxSource, Lifecycle


@dataclass(frozen=True)
class IncomeEntry:
    account_id: int
    symbol_id: str | None
    event_type: IncomeType
    date: str
    facts: IncomeFacts
    """An FX rate here was entered with the income."""


def record_income(session: Session, entry: IncomeEntry, now: datetime) -> Activity:
    """An active entry of the same type, scope, date, and facts is refused. A CAD payment
    without an entered rate takes 1, as a CAD trade does; a USD one keeps none."""
    check_income(entry.event_type, entry.symbol_id is not None, entry.facts)
    rate, source = entry.facts.fx_rate_to_cad, FxSource.REPORTED
    if rate is None and entry.facts.currency == "CAD":
        rate, source = Decimal(1), FxSource.MARKET
    facts = asdict(replace(entry.facts, fx_rate_to_cad=rate))
    facts["fx_rate_source"] = None if rate is None else source
    kind = entry.event_type.replace("_", " ").lower()
    scope = Scope(entry.account_id, entry.symbol_id, entry.event_type, entry.date)
    duplicate = f"This {kind} is already recorded on {entry.date}."
    return record(session, scope, IncomeDetail, facts, now, duplicate)


@dataclass(frozen=True)
class IncomeRow:
    activity: Activity
    detail: IncomeDetail
    instrument: Instrument | None
    account_name: str
    portfolio_name: str
    result: IncomeResult


def read_income(
    session: Session, where: Sequence[ColumnElement[bool]] = ()
) -> tuple[list[IncomeRow], IncomeAggregate]:
    """An activity without its detail fails the whole read rather than leaving a gap in the
    totals."""
    query = (
        select(Activity, IncomeDetail, Instrument, Account.name, Portfolio.name)
        .outerjoin(IncomeDetail, IncomeDetail.activity_id == Activity.id)
        .outerjoin(Instrument, Instrument.symbol_id == Activity.symbol_id)
        .join(Account, Account.id == Activity.account_id)
        .join(Portfolio, Portfolio.id == Account.portfolio_id)
        .where(
            Activity.lifecycle_status == Lifecycle.ACTIVE,
            Activity.event_type.in_(list(IncomeType)),
            *where,
        )
        .order_by(
            Activity.effective_date.desc(), Activity.same_day_order.desc(), Activity.id.desc()
        )
    )
    rows: list[IncomeRow] = []
    for activity, detail, instrument, account_name, portfolio_name in session.execute(query):
        if detail is None:
            raise RuntimeError(f"Income activity {activity.id} has no detail.")
        facts = IncomeFacts(
            **{item.name: getattr(detail, item.name) for item in fields(IncomeFacts)}
        )
        result = income_result(
            str(activity.id), IncomeType(activity.event_type), activity.symbol_id, facts
        )
        rows.append(IncomeRow(activity, detail, instrument, account_name, portfolio_name, result))
    return rows, aggregate_income(row.result for row in rows)
