"""FX rates."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"

PLAIN_DATE = "~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"


def upgrade() -> None:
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
