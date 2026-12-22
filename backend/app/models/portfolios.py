from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

NAME_CHECK = "name = btrim(name) AND length(name) BETWEEN 1 AND 100"


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (CheckConstraint(NAME_CHECK),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Account(Base):
    """Positions are per account and instrument."""

    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("portfolio_id", "name"), CheckConstraint(NAME_CHECK))

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    name: Mapped[str]
