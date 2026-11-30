from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Quote(Base):
    """The latest quote for an instrument."""

    __tablename__ = "quotes"

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    price: Mapped[Decimal | None]
    previous_close: Mapped[Decimal | None]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PriceHistory(Base):
    """One daily bar. `close` is the price; `adj_close` is stored and never computed with."""

    __tablename__ = "price_history"
    __table_args__ = (
        CheckConstraint("date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        CheckConstraint("close > 0 AND close < 'Infinity'"),
    )

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    date: Mapped[str] = mapped_column(primary_key=True)
    open: Mapped[Decimal | None]
    high: Mapped[Decimal | None]
    low: Mapped[Decimal | None]
    close: Mapped[Decimal]
    adj_close: Mapped[Decimal | None]
    volume: Mapped[int | None] = mapped_column(BigInteger)
    provider: Mapped[str]


class DividendHistory(Base):
    """One dividend from the market data provider. Income received is recorded separately."""

    __tablename__ = "dividend_history"
    __table_args__ = (
        CheckConstraint("ex_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        CheckConstraint("pay_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        CheckConstraint("amount > 0 AND amount < 'Infinity'"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'"),
    )

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    ex_date: Mapped[str] = mapped_column(primary_key=True)
    pay_date: Mapped[str | None]
    amount: Mapped[Decimal]
    currency: Mapped[str]
    provider: Mapped[str]
