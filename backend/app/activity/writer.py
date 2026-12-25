from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from app.errors import NotFound, Refused
from app.models import Account, Activity, IncomeDetail, TradeDetail, TransferDetail
from app.models.activity import Lifecycle, Source

Detail = type[TradeDetail] | type[IncomeDetail] | type[TransferDetail]

_FX = frozenset({"fx_rate_to_cad", "fx_rate_source"})


@dataclass(frozen=True)
class Scope:
    account_id: int
    symbol_id: str | None
    event_type: str
    date: str


def record(
    session: Session,
    scope: Scope,
    detail: Detail,
    facts: Mapping[str, object],
    now: datetime,
    duplicate: str,
) -> Activity:
    """Writes an activity with its detail, holding the account until commit so its writers take
    same-day orders one at a time.

    An active activity with the same scope and facts, the FX rate aside, is refused with the
    `duplicate` message. The activity is ordered after every one of its instrument already
    recorded on its date, voided ones included, so an order is never reused. One without an
    instrument takes order 0.
    """
    locked = session.scalar(
        select(Account.id).where(Account.id == scope.account_id).with_for_update()
    )
    if locked is None:
        raise NotFound("Account not found")
    where = (
        Activity.account_id == scope.account_id,
        Activity.symbol_id.is_not_distinct_from(scope.symbol_id),
        Activity.effective_date == scope.date,
    )
    same = (
        getattr(detail, name).is_not_distinct_from(value)
        for name, value in facts.items()
        if name not in _FX
    )
    if session.scalar(
        select(
            exists()
            .where(detail.activity_id == Activity.id)
            .where(
                *where,
                Activity.event_type == scope.event_type,
                Activity.lifecycle_status == Lifecycle.ACTIVE,
                *same,
            )
        )
    ):
        raise Refused(duplicate)
    latest = None
    if scope.symbol_id is not None:
        latest = session.scalar(select(func.max(Activity.same_day_order)).where(*where))
    activity = Activity(
        account_id=scope.account_id,
        symbol_id=scope.symbol_id,
        event_type=scope.event_type,
        effective_date=scope.date,
        same_day_order=0 if latest is None else latest + 1,
        lifecycle_status=Lifecycle.ACTIVE,
        source=Source.MANUAL,
        created_at=now,
    )
    session.add(activity)
    session.flush()
    session.add(detail(activity_id=activity.id, event_type=scope.event_type, **facts))
    session.flush()
    return activity


def void(
    session: Session,
    ids: Collection[int] | None,
    event_types: Iterable[str],
    now: datetime,
    reason: str = "deleted",
) -> int:
    """Void the active activities of `event_types` in `ids`, or every one when `ids` is `None`.
    Returns how many were voided; ids that are unknown, of another type, or already voided are
    skipped."""
    query = (
        update(Activity)
        .where(
            Activity.lifecycle_status == Lifecycle.ACTIVE,
            Activity.event_type.in_(list(event_types)),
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
