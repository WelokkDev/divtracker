from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.checks import plain_date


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
        CheckConstraint(plain_date("date")),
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
        CheckConstraint(plain_date("ex_date")),
        CheckConstraint(plain_date("pay_date")),
        CheckConstraint("amount > 0 AND amount < 'Infinity'"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'"),
    )

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    ex_date: Mapped[str] = mapped_column(primary_key=True)
    pay_date: Mapped[str | None]
    amount: Mapped[Decimal]
    currency: Mapped[str]
    provider: Mapped[str]


class InstrumentProfile(Base):
    """Descriptive only: nothing computes with it."""

    __tablename__ = "instrument_profiles"
    __table_args__ = (
        CheckConstraint(plain_date("inception_date")),
        CheckConstraint("expense_ratio >= 0 AND expense_ratio < 1"),
    )

    symbol_id: Mapped[str] = mapped_column(ForeignKey("instruments.symbol_id"), primary_key=True)
    exchange: Mapped[str | None]
    asset_type: Mapped[str | None]
    sector: Mapped[str | None]
    industry: Mapped[str | None]
    category: Mapped[str | None]
    fund_family: Mapped[str | None]
    expense_ratio: Mapped[Decimal | None]
    inception_date: Mapped[str | None]
    website: Mapped[str | None]
    description: Mapped[str | None]
    provider: Mapped[str]


class FxRate(Base):
    """One daily close of a currency pair: how many CAD one USD bought on `date` for `USD_CAD`."""

    __tablename__ = "fx_rates"
    __table_args__ = (
        CheckConstraint("pair ~ '^[A-Z]{3}_[A-Z]{3}$'"),
        CheckConstraint(plain_date("date")),
        CheckConstraint("close > 0 AND close < 'Infinity'"),
    )

    pair: Mapped[str] = mapped_column(primary_key=True)
    date: Mapped[str] = mapped_column(primary_key=True)
    close: Mapped[Decimal]
    provider: Mapped[str]
