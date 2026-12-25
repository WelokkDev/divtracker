from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from app.accounting.income import (
    Amount,
    CashDistribution,
    Category,
    IncomeFacts,
    IncomeType,
    NeutralAmount,
    ReturnOfCapital,
    StockDividend,
    check_income,
)
from app.activity.income import IncomeEntry, IncomeRow, read_income, record_income
from app.clock import utc_today
from app.instruments.identity import Currency, clean_symbol_id
from app.models import Account, Activity
from app.routers.deps import ProviderDep, SessionDep, refusals, track
from app.routers.inputs import activity_filters, entry_date, require
from app.routers.schemas import (
    DeletedOut,
    DeleteIn,
    MagnitudeIn,
    PlainDecimal,
    PositiveIn,
    delete_activities,
)

router = APIRouter(prefix="/income", tags=["income"])


class IncomeIn(BaseModel):
    """A fact left out is unknown."""

    model_config = ConfigDict(extra="forbid")

    account_id: int
    event_type: IncomeType
    date: str
    symbol_id: str | None = None
    """Interest and other income may name no security."""
    currency: Currency | None = None
    gross_amount: MagnitudeIn | None = None
    net_amount: MagnitudeIn | None = None
    amount: MagnitudeIn | None = None
    withholding_tax_amount: MagnitudeIn | None = None
    withholding_tax_currency: Currency | None = None
    per_share_rate: MagnitudeIn | None = None
    ex_date: str | None = None
    pay_date: str | None = None
    quantity: PositiveIn | None = None
    reported_value_amount: MagnitudeIn | None = None
    reported_value_currency: Currency | None = None
    cash_in_lieu_amount: MagnitudeIn | None = None
    cash_in_lieu_currency: Currency | None = None
    fx_rate_to_cad: PositiveIn | None = None
    """Left out, it is 1 for a CAD payment and unknown for a USD one."""


class AmountOut(BaseModel):
    value: PlainDecimal
    currency: str
    derived: bool
    """Worked out from the other amounts rather than entered."""


class SecurityOut(BaseModel):
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None


class IncomeOut(BaseModel):
    id: int
    event_type: IncomeType
    date: str
    account_id: int
    account_name: str
    portfolio_name: str
    security: SecurityOut | None
    """Interest and other income may name none."""
    currency: str | None
    """The payment's, which may differ from the security's."""
    gross: AmountOut | None
    net: AmountOut | None
    withholding: AmountOut | None
    amount: AmountOut | None
    """A return of capital, interest, or other income."""
    consistent: bool | None
    """A distribution's: false when its gross, net, and withholding disagree."""
    quantity: PlainDecimal | None
    """Shares received as a stock dividend."""
    reported_value: AmountOut | None
    cash_in_lieu: AmountOut | None
    per_share_rate: PlainDecimal | None
    ex_date: str | None
    pay_date: str | None
    fx_rate_to_cad: PlainDecimal | None


class SubtotalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: Category
    metric: str
    scope: str
    """A currency, or the security for stock dividend shares."""
    event_count: int
    known_count: int
    unknown_count: int
    unscoped_unknown_count: int
    derived_count: int
    known_sum: PlainDecimal
    total: PlainDecimal | None
    """`None` unless every value it covers is known."""


class CoverageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: Category
    metric: str
    event_count: int
    known_count: int
    unknown_count: int
    unscoped_unknown_count: int
    scopes: list[str]


class SummaryOut(BaseModel):
    """Per currency. Nothing is converted or summed across currencies."""

    event_count: int
    inconsistent_count: int
    subtotals: list[SubtotalOut]
    coverage: list[CoverageOut]


class IncomeListOut(BaseModel):
    items: list[IncomeOut]
    """Newest first."""
    summary: SummaryOut


def _amount(amount: Amount | None) -> AmountOut | None:
    if amount is None:
        return None
    return AmountOut(value=amount.value, currency=amount.currency, derived=amount.derived)


def _out(row: IncomeRow) -> IncomeOut:
    activity, detail, instrument, result = row.activity, row.detail, row.instrument, row.result
    gross = net = withholding = amount = reported_value = cash_in_lieu = None
    consistent = None
    match result:
        case CashDistribution():
            gross, net, withholding = result.gross, result.net, result.withholding
            consistent = result.consistent
        case ReturnOfCapital():
            amount = result.amount
        case StockDividend():
            reported_value, cash_in_lieu = result.reported_value, result.cash_in_lieu
        case NeutralAmount():
            amount, withholding = result.amount, result.withholding
    return IncomeOut(
        id=activity.id,
        event_type=result.event_type,
        date=activity.effective_date,
        account_id=activity.account_id,
        account_name=row.account_name,
        portfolio_name=row.portfolio_name,
        security=None
        if instrument is None
        else SecurityOut(
            symbol_id=instrument.symbol_id,
            symbol=instrument.symbol,
            currency=instrument.currency,
            display_name=instrument.display_name,
        ),
        currency=detail.currency,
        gross=_amount(gross),
        net=_amount(net),
        withholding=_amount(withholding),
        amount=_amount(amount),
        consistent=consistent,
        quantity=detail.quantity,
        reported_value=_amount(reported_value),
        cash_in_lieu=_amount(cash_in_lieu),
        per_share_rate=detail.per_share_rate,
        ex_date=detail.ex_date,
        pay_date=detail.pay_date,
        fx_rate_to_cad=detail.fx_rate_to_cad,
    )


@router.get("")
def list_income(
    session: SessionDep,
    from_: Annotated[str | None, Query(alias="from")] = None,
    to: str | None = None,
    accounts: str | None = None,
) -> IncomeListOut:
    """Active income and its subtotals. Filters are inclusive; `accounts` is comma separated."""
    rows, aggregate = read_income(session, activity_filters(from_, to, accounts))
    return IncomeListOut(
        items=[_out(row) for row in rows],
        summary=SummaryOut(
            event_count=aggregate.event_count,
            inconsistent_count=aggregate.inconsistent_count,
            subtotals=[SubtotalOut.model_validate(s) for s in aggregate.subtotals.values()],
            coverage=[CoverageOut.model_validate(c) for c in aggregate.coverage.values()],
        ),
    )


@router.post("", status_code=201)
def enter_income(body: IncomeIn, session: SessionDep, provider: ProviderDep) -> IncomeOut:
    """Calls the provider only to track a security that is not tracked yet. A refused entry
    tracks nothing. A USD payment's FX rate is never looked up."""
    day = entry_date(body.date, "date", utc_today(), "Income")
    symbol_id = None
    if body.symbol_id is not None:
        symbol_id = clean_symbol_id(body.symbol_id)
        if symbol_id is None:
            raise HTTPException(422, "`symbol_id` must be SYMBOL_CURRENCY.")
    require(session, Account, body.account_id, "Account")
    facts = IncomeFacts(
        **body.model_dump(exclude={"account_id", "event_type", "date", "symbol_id"})
    )
    with refusals():
        check_income(body.event_type, symbol_id is not None, facts)
    if symbol_id is not None:
        track(session, provider, symbol_id)
    entry = IncomeEntry(body.account_id, symbol_id, body.event_type, day, facts)
    with refusals():
        activity = record_income(session, entry, datetime.now(UTC))
    rows, _ = read_income(session, [Activity.id == activity.id])
    session.commit()
    return _out(rows[0])


@router.delete("")
def delete_income(body: DeleteIn, session: SessionDep) -> DeletedOut:
    return delete_activities(session, body, IncomeType)
