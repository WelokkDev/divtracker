from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import ColumnElement, select, tuple_
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import Disposition
from app.accounting.positions import (
    Cause,
    Event,
    Kind,
    Position,
    Split,
    Unknown,
    evaluate,
    realized_in_cad,
)
from app.instruments.identity import split_symbol_id
from app.models import (
    Activity,
    CorporateAction,
    CorporateActionObservation,
    IncomeDetail,
    TradeDetail,
    TransferDetail,
)
from app.models.activity import Lifecycle

Pair = tuple[int, str]
"""`(account_id, symbol_id)`."""


def pair_of(activity: Activity) -> Pair:
    if activity.symbol_id is None:
        raise ValueError(f"Activity {activity.id} names no instrument.")
    return activity.account_id, activity.symbol_id


@dataclass(frozen=True)
class PairPosition:
    position: Position
    realized_cad: Decimal | None
    """Lifetime realized P&L, each result converted at the rate recorded on its activity."""
    unknown: Unknown | None
    """Why the quantity or the basis is unknown or, once closed, `realized_cad`."""


def positions(
    session: Session,
    today: str,
    account_ids: Collection[int] | None = None,
    pairs: Collection[Pair] | None = None,
) -> dict[Pair, PairPosition]:
    """Every position with an active trade, transfer, stock dividend, or return of capital, as
    of `today`.

    An amount counts toward the basis only in the instrument's currency; in another one it is
    unknown, never converted. Splits come from the recorded facts. A provider report that
    conflicts with a fact while shares are held makes the quantity unknown until it is settled;
    so does an activity whose detail cannot be read.
    """
    where: list[ColumnElement[bool]] = [
        Activity.lifecycle_status == Lifecycle.ACTIVE,
        Activity.event_type.in_(list(Kind)),
    ]
    if account_ids is not None:
        where.append(Activity.account_id.in_(account_ids))
    if pairs is not None:
        where.append(tuple_(Activity.account_id, Activity.symbol_id).in_(list(pairs)))
    rows = session.execute(
        select(Activity, TradeDetail, IncomeDetail, TransferDetail)
        .outerjoin(TradeDetail, TradeDetail.activity_id == Activity.id)
        .outerjoin(IncomeDetail, IncomeDetail.activity_id == Activity.id)
        .outerjoin(TransferDetail, TransferDetail.activity_id == Activity.id)
        .where(*where)
    ).all()
    events: dict[Pair, list[Event]] = defaultdict(list)
    missing: dict[Pair, list[str]] = defaultdict(list)
    rates: dict[str, Decimal | None] = {}
    for activity, trade, income, transfer in rows:
        pair = pair_of(activity)
        event = _event(activity, split_symbol_id(pair[1])[1], trade, income, transfer)
        if event is None:
            missing[pair].append(activity.effective_date)
            continue
        events[pair].append(event)
        rated = trade or income
        rates[event.event_id] = None if rated is None else rated.fx_rate_to_cad
    held = events.keys() | missing.keys()
    symbols = {symbol_id for _, symbol_id in held}
    splits = _splits(session, symbols)
    found: dict[Pair, PairPosition] = {}
    for pair in held:
        position = evaluate(events[pair], splits[pair[1]], today, missing[pair])
        found[pair] = PairPosition(
            position,
            realized_in_cad(position, rates),
            _why_unknown(position, events[pair], rates),
        )
    return found


def _why_unknown(
    position: Position, events: Collection[Event], rates: Mapping[str, Decimal | None]
) -> Unknown | None:
    if position.quantity != 0:
        return position.unknown
    unrated = [
        Unknown(Cause.RATE, event.date, event.kind)
        for event in events
        if event.event_id in position.realized and rates[event.event_id] is None
    ]
    return position.realized_unknown or min(unrated, key=lambda why: why.date, default=None)


def _native(amount: Decimal | None, stated: str | None, currency: str) -> Decimal | None:
    return amount if stated == currency else None


def _event(
    activity: Activity,
    currency: str,
    trade: TradeDetail | None,
    income: IncomeDetail | None,
    transfer: TransferDetail | None,
) -> Event | None:
    """`None` when its detail is missing or incomplete."""
    kind = Kind(activity.event_type)
    base = (str(activity.id), kind, activity.effective_date)
    order = activity.same_day_order
    if trade is not None:
        amount = trade.total_cost if kind == Kind.BUY else trade.net_proceeds
        return Event(*base, trade.quantity, amount, order)
    if transfer is not None:
        basis = transfer.transferred_basis_amount if kind == Kind.TRANSFER_IN else None
        basis = _native(basis, transfer.transferred_basis_currency, currency)
        return Event(*base, transfer.quantity, basis, order)
    if income is None:
        return None
    if kind == Kind.STOCK_DIVIDEND:
        if income.quantity is None:
            return None
        value = _native(income.reported_value_amount, income.reported_value_currency, currency)
        return Event(*base, income.quantity, value, order)
    return Event(*base, Decimal(0), _native(income.amount, income.currency, currency), order)


def _splits(session: Session, symbols: Collection[str]) -> dict[str, list[Split]]:
    """The recorded splits, and each unsettled conflict as a split with no ratio."""
    found: dict[str, list[Split]] = defaultdict(list)
    for fact in session.scalars(
        select(CorporateAction).where(CorporateAction.symbol_id.in_(symbols))
    ):
        found[fact.symbol_id].append(
            Split(str(fact.id), fact.ex_date, fact.old_shares, fact.new_shares)
        )
    for symbol_id, ex_date in session.execute(
        select(CorporateActionObservation.symbol_id, CorporateActionObservation.ex_date)
        .where(
            CorporateActionObservation.symbol_id.in_(symbols),
            CorporateActionObservation.disposition == Disposition.UNRESOLVED_CONFLICT,
        )
        .distinct()
    ):
        found[symbol_id].append(Split("conflict", ex_date, None, None))
    return found
