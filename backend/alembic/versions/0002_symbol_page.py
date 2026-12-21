"""Price and dividend history, corporate actions, profiles, and deactivation."""

import sqlalchemy as sa
from alembic import op

EX_DATE = "ex_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"
LOWEST_TERMS = (
    "old_shares > 0 AND old_shares < 'Infinity' AND new_shares > 0 AND new_shares < 'Infinity'"
    " AND old_shares <> new_shares"
    " AND old_shares = trunc(old_shares) AND new_shares = trunc(new_shares)"
    " AND gcd(old_shares, new_shares) = 1"
)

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
    op.create_table(
        "corporate_action_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), nullable=False),
        sa.Column("ex_date", sa.String(), nullable=False),
        sa.Column("old_shares", sa.Numeric(), nullable=False),
        sa.Column("new_shares", sa.Numeric(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("disposition", sa.String(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("symbol_id", "ex_date", "old_shares", "new_shares", "provider"),
        sa.CheckConstraint(EX_DATE),
        sa.CheckConstraint(LOWEST_TERMS),
        sa.CheckConstraint(
            "disposition IN ('established', 'corroborating', 'unresolved_conflict',"
            " 'resolved_kept', 'superseded')"
        ),
    )
    op.create_table(
        "corporate_actions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), nullable=False),
        sa.Column("ex_date", sa.String(), nullable=False),
        sa.Column("old_shares", sa.Numeric(), nullable=False),
        sa.Column("new_shares", sa.Numeric(), nullable=False),
        sa.Column(
            "established_by", sa.Integer(), sa.ForeignKey("corporate_action_observations.id")
        ),
        sa.Column("establishment", sa.String(), nullable=False),
        sa.Column("established_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("symbol_id", "ex_date"),
        sa.CheckConstraint(EX_DATE),
        sa.CheckConstraint(LOWEST_TERMS),
        sa.CheckConstraint("establishment IN ('automatic', 'resolution', 'manual')"),
        sa.CheckConstraint("(establishment = 'manual') = (established_by IS NULL)"),
    )
    op.create_index("ix_corporate_actions_established_by", "corporate_actions", ["established_by"])
    op.create_table(
        "instrument_profiles",
        sa.Column(
            "symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), primary_key=True
        ),
        sa.Column("exchange", sa.String()),
        sa.Column("asset_type", sa.String()),
        sa.Column("sector", sa.String()),
        sa.Column("industry", sa.String()),
        sa.Column("category", sa.String()),
        sa.Column("fund_family", sa.String()),
        sa.Column("expense_ratio", sa.Numeric()),
        sa.Column("inception_date", sa.String()),
        sa.Column("website", sa.String()),
        sa.Column("description", sa.String()),
        sa.Column("provider", sa.String(), nullable=False),
        sa.CheckConstraint("inception_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"),
        sa.CheckConstraint("expense_ratio >= 0 AND expense_ratio < 1"),
    )
    op.add_column(
        "instruments",
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("instruments", "active")
    op.drop_table("instrument_profiles")
    op.drop_table("corporate_actions")
    op.drop_table("corporate_action_observations")
    op.drop_table("dividend_history")
    op.drop_table("price_history")
