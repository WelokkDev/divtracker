from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.accounting.corporate_actions import Disposition, Establishment
from app.db import Base

_EX_DATE = "ex_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"
_LOWEST_TERMS = (
    "old_shares > 0 AND old_shares < 'Infinity' AND new_shares > 0 AND new_shares < 'Infinity'"
    " AND old_shares <> new_shares"
    " AND old_shares = trunc(old_shares) AND new_shares = trunc(new_shares)"
    " AND gcd(old_shares, new_shares) = 1"
)


def _one_of(column: str, values: type[Disposition] | type[Establishment]) -> str:
    return f"{column} IN ({', '.join(f"'{value}'" for value in values)})"


class CorporateActionObservation(Base):
    """A split as a provider reported it, and where that report stands against the fact."""

    __tablename__ = "corporate_action_observations"
    __table_args__ = (
        UniqueConstraint("symbol_id", "ex_date", "old_shares", "new_shares", "provider"),
        CheckConstraint(_EX_DATE),
        CheckConstraint(_LOWEST_TERMS),
        CheckConstraint(_one_of("disposition", Disposition)),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"))
    ex_date: Mapped[str]
    old_shares: Mapped[Decimal]
    new_shares: Mapped[Decimal]
    provider: Mapped[str]
    disposition: Mapped[str]
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CorporateAction(Base):
    """A split accounting applies: at most one per instrument and ex-date.

    Established from a provider's report or entered by hand; trades, income, and imports never
    change it.
    """

    __tablename__ = "corporate_actions"
    __table_args__ = (
        UniqueConstraint("symbol_id", "ex_date"),
        CheckConstraint(_EX_DATE),
        CheckConstraint(_LOWEST_TERMS),
        CheckConstraint(_one_of("establishment", Establishment)),
        CheckConstraint("(establishment = 'manual') = (established_by IS NULL)"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"))
    ex_date: Mapped[str]
    old_shares: Mapped[Decimal]
    new_shares: Mapped[Decimal]
    established_by: Mapped[int | None] = mapped_column(
        ForeignKey("corporate_action_observations.id"), index=True
    )
    establishment: Mapped[str]
    established_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
