from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from app.accounting.positions import Side
from app.errors import NotFound, Refused
from app.models import Account, Activity, TradeDetail
from app.models.activity import FxSource, Lifecycle, Source


@dataclass(frozen=True)
class TradeEntry:
    """Price and commission are in the instrument's currency."""

    account_id: int
    symbol_id: str
    side: Side
    date: str
    quantity: Decimal
    price: Decimal
    commission: Decimal
    fx_rate_to_cad: Decimal
    fx_rate_source: FxSource


def record_trade(session: Session, entry: TradeEntry, now: datetime) -> Activity:
    """An active trade with the same side, instrument, date, and economics is refused. The trade
    is ordered after every trade of that instrument already recorded on its date, voided ones
    included, so an order is never reused."""
    locked = session.scalar(
        select(Account.id).where(Account.id == entry.account_id).with_for_update()
    )
    if locked is None:
        raise NotFound("Account not found")
    scope = (
        Activity.account_id == entry.account_id,
        Activity.symbol_id == entry.symbol_id,
        Activity.effective_date == entry.date,
    )
    if session.scalar(
        select(
            exists()
            .where(TradeDetail.activity_id == Activity.id)
            .where(
                *scope,
                Activity.lifecycle_status == Lifecycle.ACTIVE,
                Activity.event_type == entry.side,
                TradeDetail.quantity == entry.quantity,
                TradeDetail.unit_price == entry.price,
                TradeDetail.commission == entry.commission,
            )
        )
    ):
        raise Refused(
            f"This {entry.side} is already recorded on {entry.date}. Enter repeated fills of "
            "one day as one trade."
        )
    latest = session.scalar(select(func.max(Activity.same_day_order)).where(*scope))
    activity = Activity(
        account_id=entry.account_id,
        symbol_id=entry.symbol_id,
        event_type=entry.side,
        effective_date=entry.date,
        same_day_order=0 if latest is None else latest + 1,
        lifecycle_status=Lifecycle.ACTIVE,
        source=Source.MANUAL,
        created_at=now,
    )
    session.add(activity)
    session.flush()
    gross = entry.quantity * entry.price
    session.add(
        TradeDetail(
            activity_id=activity.id,
            event_type=entry.side,
            quantity=entry.quantity,
            unit_price=entry.price,
            commission=entry.commission,
            total_cost=gross + entry.commission if entry.side == Side.BUY else None,
            net_proceeds=gross - entry.commission if entry.side == Side.SELL else None,
            fx_rate_to_cad=entry.fx_rate_to_cad,
            fx_rate_source=entry.fx_rate_source,
        )
    )
    session.flush()
    return activity


def void_trades(
    session: Session, ids: Collection[int] | None, now: datetime, reason: str = "deleted"
) -> int:
    """Void the active trades in `ids`, or every one when `ids` is `None`. Returns how many were
    voided; ids that are unknown or already voided are skipped."""
    query = (
        update(Activity)
        .where(
            Activity.lifecycle_status == Lifecycle.ACTIVE,
            Activity.event_type.in_(list(Side)),
        )
        .values(
            lifecycle_status=Lifecycle.VOIDED,
            lifecycle_changed_at=now,
            lifecycle_change_reason=reason,
        )
        .returning(Activity.id)
    )
    if ids is not None:
        query = query.where(Activity.id.in_(ids))
    return len(session.execute(query).all())
