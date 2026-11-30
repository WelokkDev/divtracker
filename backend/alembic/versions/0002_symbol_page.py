"""Price and dividend history."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "price_history",
        sa.Column(
            "symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), primary_key=True
        ),
        sa.Column("date", sa.String(), primary_key=True),
        sa.Column("open", sa.Numeric()),
        sa.Column("high", sa.Numeric()),
        sa.Column("low", sa.Numeric()),
        sa.Column("close", sa.Numeric(), nullable=False),
        sa.Column("adj_close", sa.Numeric()),
        sa.Column("volume", sa.BigInteger()),
        sa.Column("provider", sa.String(), nullable=False),
        sa.CheckConstraint("date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        sa.CheckConstraint("close > 0 AND close < 'Infinity'"),
    )
    op.create_table(
        "dividend_history",
        sa.Column(
            "symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), primary_key=True
        ),
        sa.Column("ex_date", sa.String(), primary_key=True),
        sa.Column("pay_date", sa.String()),
        sa.Column("amount", sa.Numeric(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.CheckConstraint("ex_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        sa.CheckConstraint("pay_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        sa.CheckConstraint("amount > 0 AND amount < 'Infinity'"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'"),
    )


def downgrade() -> None:
    op.drop_table("dividend_history")
    op.drop_table("price_history")
