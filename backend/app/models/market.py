from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Quote(Base):
    """The latest quote for an instrument."""

    __tablename__ = "quotes"

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    price: Mapped[Decimal | None]
    previous_close: Mapped[Decimal | None]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
