"""Portfolios, accounts, and FX rates."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"

NAME = "name = btrim(name) AND length(name) BETWEEN 1 AND 100"
PLAIN_DATE = "~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"


def upgrade() -> None:
    op.create_table(
        "portfolios",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.CheckConstraint(NAME),
    )
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("portfolios.id"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.UniqueConstraint("portfolio_id", "name"),
        sa.CheckConstraint(NAME),
    )
    op.create_table(
        "fx_rates",
        sa.Column("pair", sa.String(), primary_key=True),
        sa.Column("date", sa.String(), primary_key=True),
        sa.Column("close", sa.Numeric(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.CheckConstraint("pair ~ '^[A-Z]{3}_[A-Z]{3}$'"),
        sa.CheckConstraint(f"date {PLAIN_DATE}"),
        sa.CheckConstraint("close > 0 AND close < 'Infinity'"),
    )


def downgrade() -> None:
    op.drop_table("fx_rates")
    op.drop_table("accounts")
    op.drop_table("portfolios")
