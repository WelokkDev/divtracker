from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import ColumnElement, select, tuple_
from sqlalchemy.orm import Session

from app.accounting.corporate_actions import Disposition
from app.accounting.positions import (
    Position,
    Side,
    Split,
    Trade,
    evaluate,
    realized_in_cad,
)
from app.models import Activity, CorporateAction, CorporateActionObservation, TradeDetail
from app.models.activity import Lifecycle

Pair = tuple[int, str]
"""`(account_id, symbol_id)`."""


@dataclass(frozen=True)
class PairPosition:
    position: Position
    realized_cad: Decimal | None
    """Lifetime realized P&L, each SELL converted at its own recorded rate."""


def positions(
    session: Session,
    today: str,
    account_ids: Collection[int] | None = None,
    pairs: Collection[Pair] | None = None,
) -> dict[Pair, PairPosition]:
    """Every position with an active trade, as of `today`.

    Splits come from the recorded facts. A provider report that conflicts with a fact, dated on
    or after a position's first trade, makes that position's quantity unknown until it is
    settled.
    """
    where: list[ColumnElement[bool]] = [Activity.lifecycle_status == Lifecycle.ACTIVE]
    if account_ids is not None:
        where.append(Activity.account_id.in_(account_ids))
    if pairs is not None:
        where.append(tuple_(Activity.account_id, Activity.symbol_id).in_(list(pairs)))
    rows = session.execute(
        select(
            Activity.id,
            Activity.account_id,
            Activity.symbol_id,
            Activity.event_type,
            Activity.effective_date,
            Activity.same_day_order,
            TradeDetail.quantity,
            TradeDetail.total_cost,
            TradeDetail.net_proceeds,
            TradeDetail.fx_rate_to_cad,
        )
        .join(TradeDetail, TradeDetail.activity_id == Activity.id)
        .where(*where)
    ).all()
    trades: dict[Pair, list[Trade]] = defaultdict(list)
    rates: dict[str, Decimal | None] = {}
    for row in rows:
        side = Side(row.event_type)
        event_id = str(row.id)
        amount = row.total_cost if side == Side.BUY else row.net_proceeds
        trades[row.account_id, row.symbol_id].append(
            Trade(event_id, side, row.effective_date, row.quantity, amount, row.same_day_order)
        )
        rates[event_id] = row.fx_rate_to_cad
    symbols = {symbol_id for _, symbol_id in trades}
    splits = _splits(session, symbols)
    conflicts = _conflict_dates(session, symbols)
    found: dict[Pair, PairPosition] = {}
    for pair, pair_trades in trades.items():
        first = min(trade.date for trade in pair_trades)
        unresolved = [day for day in conflicts[pair[1]] if day >= first]
        position = evaluate(pair_trades, splits[pair[1]], today, unresolved)
        found[pair] = PairPosition(position, realized_in_cad(position, rates))
    return found


def _splits(session: Session, symbols: Collection[str]) -> dict[str, list[Split]]:
    found: dict[str, list[Split]] = defaultdict(list)
    for fact in session.scalars(
        select(CorporateAction).where(CorporateAction.symbol_id.in_(symbols))
    ):
        found[fact.symbol_id].append(
            Split(str(fact.id), fact.ex_date, fact.old_shares, fact.new_shares)
        )
    return found


def _conflict_dates(session: Session, symbols: Collection[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = defaultdict(list)
    for symbol_id, ex_date in session.execute(
        select(CorporateActionObservation.symbol_id, CorporateActionObservation.ex_date)
        .where(
            CorporateActionObservation.symbol_id.in_(symbols),
            CorporateActionObservation.disposition == Disposition.UNRESOLVED_CONFLICT,
        )
        .distinct()
    ):
        found[symbol_id].append(ex_date)
    return found
