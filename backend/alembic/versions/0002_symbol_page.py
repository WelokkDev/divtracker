"""Price history."""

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


def downgrade() -> None:
    op.drop_table("price_history")
