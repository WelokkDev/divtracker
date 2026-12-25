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

from app.accounting.income import CASH_TYPES, NEUTRAL_TYPES, IncomeType
from app.accounting.positions import Side, TransferType
from app.db import Base
from app.instruments.identity import CURRENCIES
from app.models.checks import magnitude, one_of, plain_date, positive, together


class Lifecycle(StrEnum):
    ACTIVE = "active"
    VOIDED = "voided"


class Source(StrEnum):
    MANUAL = "manual"


class FxSource(StrEnum):
    """Where an FX rate came from: entered with the activity, or the market close."""

    REPORTED = "reported"
    MARKET = "market"


class Activity(Base):
    """A voided activity is kept and counts for nothing. `same_day_order` orders the activities
    of one instrument on one date and is never reused. Only interest and other income may name
    no instrument."""

    __tablename__ = "activities"
    __table_args__ = (
        UniqueConstraint("id", "event_type"),
        CheckConstraint(plain_date("effective_date")),
        CheckConstraint("same_day_order >= 0"),
        CheckConstraint(one_of("event_type", Side, IncomeType, TransferType)),
        CheckConstraint(f"symbol_id IS NOT NULL OR {one_of('event_type', sorted(NEUTRAL_TYPES))}"),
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
    symbol_id: Mapped[str | None] = mapped_column(ForeignKey("instruments.symbol_id"), index=True)
    event_type: Mapped[str]
    effective_date: Mapped[str]
    same_day_order: Mapped[int]
    lifecycle_status: Mapped[str]
    source: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lifecycle_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lifecycle_change_reason: Mapped[str | None]


def _detail_of(*types: type[StrEnum]) -> tuple[ForeignKeyConstraint, CheckConstraint]:
    return (
        ForeignKeyConstraint(
            ["activity_id", "event_type"], ["activities.id", "activities.event_type"]
        ),
        CheckConstraint(one_of("event_type", *types)),
    )


def _currency(column: str) -> str:
    return one_of(column, CURRENCIES)


class TradeDetail(Base):
    """Amounts are in the instrument's currency."""

    __tablename__ = "trade_details"
    __table_args__ = (
        *_detail_of(Side),
        CheckConstraint(positive("quantity")),
        CheckConstraint(magnitude("unit_price")),
        CheckConstraint(magnitude("commission")),
        CheckConstraint(magnitude("total_cost")),
        CheckConstraint("net_proceeds > '-Infinity' AND net_proceeds < 'Infinity'"),
        CheckConstraint("event_type = 'BUY' OR total_cost IS NULL"),
        CheckConstraint("event_type = 'SELL' OR net_proceeds IS NULL"),
        CheckConstraint(positive("fx_rate_to_cad")),
        CheckConstraint(together("fx_rate_to_cad", "fx_rate_source")),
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


INCOME_AMOUNTS = (
    "gross_amount",
    "net_amount",
    "amount",
    "withholding_tax_amount",
    "per_share_rate",
    "reported_value_amount",
    "cash_in_lieu_amount",
)
INCOME_CURRENCIES = (
    "currency",
    "withholding_tax_currency",
    "reported_value_currency",
    "cash_in_lieu_currency",
)
INCOME_SHAPES = (
    f"NOT {one_of('event_type', sorted(CASH_TYPES))} OR ("
    "currency IS NOT NULL AND (gross_amount IS NOT NULL OR net_amount IS NOT NULL)"
    " AND amount IS NULL AND quantity IS NULL AND reported_value_amount IS NULL"
    " AND cash_in_lieu_amount IS NULL)",
    "event_type <> 'RETURN_OF_CAPITAL' OR ("
    "currency IS NOT NULL AND amount IS NOT NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND withholding_tax_amount IS NULL"
    " AND quantity IS NULL AND reported_value_amount IS NULL AND cash_in_lieu_amount IS NULL)",
    "event_type <> 'STOCK_DIVIDEND' OR ("
    "quantity IS NOT NULL AND currency IS NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND amount IS NULL"
    " AND withholding_tax_amount IS NULL AND per_share_rate IS NULL"
    " AND ex_date IS NULL AND pay_date IS NULL)",
    f"NOT {one_of('event_type', sorted(NEUTRAL_TYPES))} OR ("
    "currency IS NOT NULL AND amount IS NOT NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND per_share_rate IS NULL"
    " AND ex_date IS NULL AND pay_date IS NULL AND quantity IS NULL"
    " AND reported_value_amount IS NULL AND cash_in_lieu_amount IS NULL)",
)
"""What each family must and must not carry. The security is checked on the activity."""


class IncomeDetail(Base):
    """Each amount is in the currency stated beside it; `currency` is the payment's."""

    __tablename__ = "income_details"
    __table_args__ = (
        *_detail_of(IncomeType),
        *(CheckConstraint(magnitude(column)) for column in INCOME_AMOUNTS),
        CheckConstraint(positive("quantity")),
        CheckConstraint(positive("fx_rate_to_cad")),
        *(CheckConstraint(_currency(column)) for column in INCOME_CURRENCIES),
        CheckConstraint(together("withholding_tax_amount", "withholding_tax_currency")),
        CheckConstraint(together("reported_value_amount", "reported_value_currency")),
        CheckConstraint(together("cash_in_lieu_amount", "cash_in_lieu_currency")),
        CheckConstraint(plain_date("ex_date")),
        CheckConstraint(plain_date("pay_date")),
        CheckConstraint(together("fx_rate_to_cad", "fx_rate_source")),
        CheckConstraint("fx_rate_to_cad IS NULL OR currency IS NOT NULL"),
        CheckConstraint(one_of("fx_rate_source", FxSource)),
        *(CheckConstraint(shape) for shape in INCOME_SHAPES),
    )

    activity_id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str]
    currency: Mapped[str | None]
    gross_amount: Mapped[Decimal | None]
    net_amount: Mapped[Decimal | None]
    amount: Mapped[Decimal | None]
    """A return of capital, interest, or other income."""
    withholding_tax_amount: Mapped[Decimal | None]
    withholding_tax_currency: Mapped[str | None]
    per_share_rate: Mapped[Decimal | None]
    ex_date: Mapped[str | None]
    pay_date: Mapped[str | None]
    quantity: Mapped[Decimal | None]
    """Shares received as a stock dividend."""
    reported_value_amount: Mapped[Decimal | None]
    reported_value_currency: Mapped[str | None]
    cash_in_lieu_amount: Mapped[Decimal | None]
    cash_in_lieu_currency: Mapped[str | None]
    fx_rate_to_cad: Mapped[Decimal | None]
    fx_rate_source: Mapped[str | None]


REFERENCE_MAX = 200


class TransferDetail(Base):
    """Each leg is its own activity."""

    __tablename__ = "transfer_details"
    __table_args__ = (
        *_detail_of(TransferType),
        CheckConstraint(positive("quantity")),
        CheckConstraint(magnitude("transferred_basis_amount")),
        CheckConstraint(magnitude("reported_market_value_amount")),
        CheckConstraint(_currency("transferred_basis_currency")),
        CheckConstraint(_currency("reported_market_value_currency")),
        CheckConstraint(together("transferred_basis_amount", "transferred_basis_currency")),
        CheckConstraint(together("reported_market_value_amount", "reported_market_value_currency")),
        CheckConstraint(plain_date("original_acquisition_date")),
        CheckConstraint(
            "counterparty_reference = btrim(counterparty_reference)"
            f" AND length(counterparty_reference) BETWEEN 1 AND {REFERENCE_MAX}"
        ),
    )

    activity_id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str]
    quantity: Mapped[Decimal]
    transferred_basis_amount: Mapped[Decimal | None]
    """The total basis that came with the shares. Used only on a transfer in."""
    transferred_basis_currency: Mapped[str | None]
    original_acquisition_date: Mapped[str | None]
    counterparty_reference: Mapped[str | None]
    reported_market_value_amount: Mapped[Decimal | None]
    """Shown, never used in a calculation."""
    reported_market_value_currency: Mapped[str | None]
