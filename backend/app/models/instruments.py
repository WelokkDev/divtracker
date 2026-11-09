from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Instrument(Base):
    """A security in one currency: `HDIV_CAD` and `HDIV_USD` are two instruments."""

    __tablename__ = "instruments"
    __table_args__ = (
        CheckConstraint("symbol ~ '^[A-Z0-9.-]+$'"),
        CheckConstraint("currency IN ('USD', 'CAD')"),
        CheckConstraint("symbol_id = symbol || '_' || currency"),
    )

    symbol_id: Mapped[str] = mapped_column(primary_key=True)
    symbol: Mapped[str]
    currency: Mapped[str]
    display_name: Mapped[str | None]
