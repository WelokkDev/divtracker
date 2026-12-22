from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.accounting.positions import Side
from app.db import Base
from app.models.checks import one_of, plain_date


class Lifecycle(StrEnum):
    ACTIVE = "active"
    VOIDED = "voided"


class Source(StrEnum):
    MANUAL = "manual"


class FxSource(StrEnum):
    """Where a trade's FX rate came from: entered with the trade, or the market close."""

    REPORTED = "reported"
    MARKET = "market"


class Activity(Base):
    """A voided activity is kept and counts for nothing. `same_day_order` orders the activities
    of one instrument on one date and is never reused."""

    __tablename__ = "activities"
    __table_args__ = (
        UniqueConstraint("id", "event_type"),
        CheckConstraint(plain_date("effective_date")),
        CheckConstraint("same_day_order >= 0"),
        CheckConstraint(one_of("event_type", Side)),
        CheckConstraint(one_of("lifecycle_status", Lifecycle)),
        CheckConstraint(one_of("source", Source)),
        CheckConstraint(
            "(lifecycle_status = 'active')"
            " = (lifecycle_changed_at IS NULL AND lifecycle_change_reason IS NULL)"
        ),
        CheckConstraint(
            "lifecycle_changed_at IS NULL"
            " OR (lifecycle_change_reason IS NOT NULL AND btrim(lifecycle_change_reason) <> '')"
        ),
        Index("ix_activities_scope", "account_id", "symbol_id", "effective_date"),
        Index(
            "uq_activities_active_order",
            "account_id",
            "symbol_id",
            "effective_date",
            "same_day_order",
            unique=True,
            postgresql_where=text("lifecycle_status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), index=True)
    event_type: Mapped[str]
    effective_date: Mapped[str]
    same_day_order: Mapped[int]
    lifecycle_status: Mapped[str]
    source: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lifecycle_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lifecycle_change_reason: Mapped[str | None]


class TradeDetail(Base):
    """Amounts are in the instrument's currency."""

    __tablename__ = "trade_details"
    __table_args__ = (
        ForeignKeyConstraint(
            ["activity_id", "event_type"], ["activities.id", "activities.event_type"]
        ),
        CheckConstraint(one_of("event_type", Side)),
        CheckConstraint("quantity > 0 AND quantity < 'Infinity'"),
        CheckConstraint("unit_price >= 0 AND unit_price < 'Infinity'"),
        CheckConstraint("commission >= 0 AND commission < 'Infinity'"),
        CheckConstraint("total_cost >= 0 AND total_cost < 'Infinity'"),
        CheckConstraint("net_proceeds > '-Infinity' AND net_proceeds < 'Infinity'"),
        CheckConstraint("event_type = 'BUY' OR total_cost IS NULL"),
        CheckConstraint("event_type = 'SELL' OR net_proceeds IS NULL"),
        CheckConstraint("fx_rate_to_cad > 0 AND fx_rate_to_cad < 'Infinity'"),
        CheckConstraint("(fx_rate_to_cad IS NULL) = (fx_rate_source IS NULL)"),
        CheckConstraint(one_of("fx_rate_source", FxSource)),
    )

    activity_id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str]
    quantity: Mapped[Decimal]
    unit_price: Mapped[Decimal | None]
    commission: Mapped[Decimal | None]
    total_cost: Mapped[Decimal | None]
    """What a BUY cost, commission included."""
    net_proceeds: Mapped[Decimal | None]
    """What a SELL brought in after commission. Negative when the commission exceeds the sale."""
    fx_rate_to_cad: Mapped[Decimal | None]
    fx_rate_source: Mapped[str | None]
