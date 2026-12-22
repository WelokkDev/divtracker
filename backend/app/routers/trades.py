from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, Row, Select, func, select

from app.accounting.dates import plain_date
from app.accounting.positions import Side
from app.activity.positions import positions
from app.activity.trades import TradeEntry, record_trade, void_trades
from app.clock import utc_today
from app.instruments.fx import rate_on
from app.instruments.identity import Currency, clean_symbol_id, make_symbol_id
from app.models import Account, Activity, Instrument, Portfolio, TradeDetail
from app.models.activity import FxSource, Lifecycle
from app.routers.deps import ProviderDep, SessionDep, refusals, register_instrument
from app.routers.inputs import MAX_ID, clean_ticker, parse_ids, require
from app.routers.schemas import PlainDecimal

router = APIRouter(prefix="/trades", tags=["trades"])

Positive = Annotated[Decimal, Field(gt=0)]
SORT_KEYS_MAX = 3


class TradeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: int
    symbol: str
    currency: Currency
    side: Side
    trade_date: str
    quantity: Positive
    price: Positive
    commission: Annotated[Decimal, Field(ge=0)] = Decimal(0)
    fx_rate_to_cad: Positive | None = None
    """Left out, it is 1 for CAD and the USD/CAD close on the trade date for USD."""


class TradeOut(BaseModel):
    id: int
    trade_date: str
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    account_id: int
    account_name: str
    portfolio_name: str
    side: Side
    quantity: PlainDecimal
    price: PlainDecimal | None
    commission: PlainDecimal | None
    total_cost: PlainDecimal | None
    """A BUY's cost, commission included."""
    net_proceeds: PlainDecimal | None
    """A SELL's proceeds after commission."""
    fx_rate_to_cad: PlainDecimal | None
    """As recorded on the trade."""
    realized_pnl: PlainDecimal | None
    """A SELL's, in the instrument's currency. `None` for a BUY or when unknown."""


class PostedTradeOut(TradeOut):
    position_quantity: PlainDecimal | None
    """The account's position after the trade. `None` when it cannot be established."""


class TradesOut(BaseModel):
    trades: list[TradeOut]
    total: int
    page: int
    page_size: int


class SymbolOut(BaseModel):
    symbol_id: str
    symbol: str
    currency: str


class DeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int] = []
    all: bool = False


class DeletedOut(BaseModel):
    deleted: int


SORT_COLUMNS: dict[str, Any] = {
    "trade_date": Activity.effective_date,
    "symbol": Instrument.symbol,
    "account": Account.name,
    "side": Activity.event_type,
    "quantity": TradeDetail.quantity,
    "price": TradeDetail.unit_price,
    "commission": TradeDetail.commission,
    "total_cost": TradeDetail.total_cost,
    "net_proceeds": TradeDetail.net_proceeds,
    "fx_rate_to_cad": TradeDetail.fx_rate_to_cad,
}


_TradeColumns = tuple[Activity, TradeDetail, Instrument, str, str]


def _trades() -> Select[*_TradeColumns]:
    return (
        select(Activity, TradeDetail, Instrument, Account.name, Portfolio.name)
        .join(TradeDetail, TradeDetail.activity_id == Activity.id)
        .join(Instrument, Instrument.symbol_id == Activity.symbol_id)
        .join(Account, Account.id == Activity.account_id)
        .join(Portfolio, Portfolio.id == Account.portfolio_id)
        .where(Activity.lifecycle_status == Lifecycle.ACTIVE)
    )


def _order_by(sort: str | None) -> list[Any]:
    if not sort:
        return [Activity.effective_date.desc(), Activity.id.desc()]
    keys = sort.split(",")
    if len(keys) > SORT_KEYS_MAX:
        raise HTTPException(400, f"Sort by at most {SORT_KEYS_MAX} fields.")
    order: list[Any] = []
    for key in keys:
        field, _, direction = key.strip().partition(":")
        column = SORT_COLUMNS.get(field)
        if column is None or direction not in ("asc", "desc"):
            raise HTTPException(400, f"Cannot sort by {key.strip()!r}.")
        ordered = column.desc() if direction == "desc" else column.asc()
        order.append(ordered.nulls_last())
    return [*order, Activity.id.desc()]


def _out(row: Row[*_TradeColumns], realized: Decimal | None) -> TradeOut:
    activity, detail, instrument, account_name, portfolio_name = row
    return TradeOut(
        id=activity.id,
        trade_date=activity.effective_date,
        symbol_id=instrument.symbol_id,
        symbol=instrument.symbol,
        currency=instrument.currency,
        display_name=instrument.display_name,
        account_id=activity.account_id,
        account_name=account_name,
        portfolio_name=portfolio_name,
        side=Side(activity.event_type),
        quantity=detail.quantity,
        price=detail.unit_price,
        commission=detail.commission,
        total_cost=detail.total_cost,
        net_proceeds=detail.net_proceeds,
        fx_rate_to_cad=detail.fx_rate_to_cad,
        realized_pnl=realized,
    )


@router.get("")
def list_trades(
    session: SessionDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=10, le=200)] = 50,
    from_: Annotated[str | None, Query(alias="from")] = None,
    to: str | None = None,
    accounts: str | None = None,
    symbols: str | None = None,
    side: Side | None = None,
    sort: str | None = None,
) -> TradesOut:
    """Active trades, newest first unless sorted. Filters are inclusive; `accounts` and
    `symbols` are comma separated."""
    where: list[ColumnElement[bool]] = []
    with refusals():
        if from_ is not None:
            where.append(Activity.effective_date >= plain_date(from_, "from"))
        if to is not None:
            where.append(Activity.effective_date <= plain_date(to, "to"))
    if accounts is not None:
        where.append(Activity.account_id.in_(parse_ids(accounts, "accounts")))
    if symbols is not None:
        cleaned = [clean_symbol_id(raw) for raw in symbols.split(",")]
        if None in cleaned:
            raise HTTPException(422, "`symbols` must be SYMBOL_CURRENCY ids, comma separated.")
        where.append(Activity.symbol_id.in_(cleaned))
    if side is not None:
        where.append(Activity.event_type == side)
    order = _order_by(sort)
    total = session.scalar(select(func.count()).select_from(_trades().where(*where).subquery()))
    rows = session.execute(
        _trades().where(*where).order_by(*order).offset((page - 1) * page_size).limit(page_size)
    ).all()
    held = positions(
        session, utc_today(), pairs={(row[0].account_id, row[0].symbol_id) for row in rows}
    )

    def realized(activity: Activity) -> Decimal | None:
        pair = held[activity.account_id, activity.symbol_id]
        return pair.position.realized.get(str(activity.id))

    return TradesOut(
        trades=[_out(row, realized(row[0])) for row in rows],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/symbols")
def list_traded_symbols(session: SessionDep) -> list[SymbolOut]:
    rows = session.execute(
        select(Instrument.symbol_id, Instrument.symbol, Instrument.currency)
        .where(
            Instrument.symbol_id.in_(
                select(Activity.symbol_id).where(Activity.lifecycle_status == Lifecycle.ACTIVE)
            )
        )
        .order_by(Instrument.symbol, Instrument.currency)
    ).all()
    return [SymbolOut(symbol_id=row[0], symbol=row[1], currency=row[2]) for row in rows]


@router.post("", status_code=201)
def enter_trade(body: TradeIn, session: SessionDep, provider: ProviderDep) -> PostedTradeOut:
    """Calls the provider to track a new instrument and, for a USD trade without a rate, to fetch
    the USD/CAD close. A new instrument whose splits cannot be fetched is refused: its position
    would miss them. A refused trade tracks nothing."""
    today = utc_today()
    with refusals():
        trade_date = plain_date(body.trade_date, "trade_date")
    if trade_date > today:
        raise HTTPException(422, "A trade cannot be dated after today.")
    symbol = clean_ticker(body.symbol)
    require(session, Account, body.account_id, "Account")
    if body.fx_rate_to_cad is not None:
        rate, source = body.fx_rate_to_cad, FxSource.REPORTED
    else:
        rate, source = rate_on(session, provider, body.currency, trade_date, today), FxSource.MARKET
        if rate is None:
            raise HTTPException(422, f"No FX rate is available for {trade_date}. Enter one.")
    symbol_id = make_symbol_id(symbol, body.currency)
    if session.get(Instrument, symbol_id) is None:
        register_instrument(session, provider, symbol_id, need_splits=True)
    entry = TradeEntry(
        account_id=body.account_id,
        symbol_id=symbol_id,
        side=body.side,
        date=trade_date,
        quantity=body.quantity,
        price=body.price,
        commission=body.commission,
        fx_rate_to_cad=rate,
        fx_rate_source=source,
    )
    with refusals():
        activity = record_trade(session, entry, datetime.now(UTC))
    pair = (activity.account_id, activity.symbol_id)
    position = positions(session, today, pairs=[pair])[pair].position
    row = session.execute(_trades().where(Activity.id == activity.id)).one()
    session.commit()
    trade = _out(row, position.realized.get(str(activity.id)))
    return PostedTradeOut(**trade.model_dump(), position_quantity=position.quantity)


@router.delete("")
def delete_trades(body: DeleteIn, session: SessionDep) -> DeletedOut:
    """Voids the trades: they are kept and count for nothing. Ids that are unknown or already
    voided are skipped."""
    ids = None if body.all else [id_ for id_ in body.ids if 0 < id_ <= MAX_ID]
    deleted = void_trades(session, ids, datetime.now(UTC))
    session.commit()
    return DeletedOut(deleted=deleted)
