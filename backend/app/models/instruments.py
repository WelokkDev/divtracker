from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, true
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
    active: Mapped[bool] = mapped_column(server_default=true())
    """An inactive instrument keeps what is stored but is never fetched again."""


class ProviderSymbol(Base):
    """An instrument's ticker at one market data provider, such as `ENB.TO` for `ENB_CAD`."""

    __tablename__ = "provider_symbols"
    __table_args__ = (UniqueConstraint("provider", "provider_symbol"),)

    provider: Mapped[str] = mapped_column(primary_key=True)
    symbol_id: Mapped[str] = mapped_column(
        ForeignKey("instruments.symbol_id"), primary_key=True, index=True
    )
    provider_symbol: Mapped[str]
