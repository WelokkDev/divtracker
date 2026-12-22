"""Portfolios, accounts, FX rates, and trades."""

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
    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("effective_date", sa.String(), nullable=False),
        sa.Column("same_day_order", sa.Integer(), nullable=False),
        sa.Column("lifecycle_status", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lifecycle_changed_at", sa.DateTime(timezone=True)),
        sa.Column("lifecycle_change_reason", sa.String()),
        sa.UniqueConstraint("id", "event_type"),
        sa.CheckConstraint(f"effective_date {PLAIN_DATE}"),
        sa.CheckConstraint("same_day_order >= 0"),
        sa.CheckConstraint("event_type IN ('BUY', 'SELL')"),
        sa.CheckConstraint("lifecycle_status IN ('active', 'voided')"),
        sa.CheckConstraint("source IN ('manual')"),
        sa.CheckConstraint(
            "(lifecycle_status = 'active')"
            " = (lifecycle_changed_at IS NULL AND lifecycle_change_reason IS NULL)"
        ),
        sa.CheckConstraint(
            "lifecycle_changed_at IS NULL"
            " OR (lifecycle_change_reason IS NOT NULL AND btrim(lifecycle_change_reason) <> '')"
        ),
    )
    op.create_index(
        "ix_activities_scope", "activities", ["account_id", "symbol_id", "effective_date"]
    )
    op.create_index("ix_activities_symbol_id", "activities", ["symbol_id"])
    op.create_index(
        "uq_activities_active_order",
        "activities",
        ["account_id", "symbol_id", "effective_date", "same_day_order"],
        unique=True,
        postgresql_where=sa.text("lifecycle_status = 'active'"),
    )
    op.create_table(
        "trade_details",
        sa.Column("activity_id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("quantity", sa.Numeric(), nullable=False),
        sa.Column("unit_price", sa.Numeric()),
        sa.Column("commission", sa.Numeric()),
        sa.Column("total_cost", sa.Numeric()),
        sa.Column("net_proceeds", sa.Numeric()),
        sa.Column("fx_rate_to_cad", sa.Numeric()),
        sa.Column("fx_rate_source", sa.String()),
        sa.ForeignKeyConstraint(
            ["activity_id", "event_type"], ["activities.id", "activities.event_type"]
        ),
        sa.CheckConstraint("event_type IN ('BUY', 'SELL')"),
        sa.CheckConstraint("quantity > 0 AND quantity < 'Infinity'"),
        sa.CheckConstraint("unit_price >= 0 AND unit_price < 'Infinity'"),
        sa.CheckConstraint("commission >= 0 AND commission < 'Infinity'"),
        sa.CheckConstraint("total_cost >= 0 AND total_cost < 'Infinity'"),
        sa.CheckConstraint("net_proceeds > '-Infinity' AND net_proceeds < 'Infinity'"),
        sa.CheckConstraint("event_type = 'BUY' OR total_cost IS NULL"),
        sa.CheckConstraint("event_type = 'SELL' OR net_proceeds IS NULL"),
        sa.CheckConstraint("fx_rate_to_cad > 0 AND fx_rate_to_cad < 'Infinity'"),
        sa.CheckConstraint("(fx_rate_to_cad IS NULL) = (fx_rate_source IS NULL)"),
        sa.CheckConstraint("fx_rate_source IN ('reported', 'market')"),
    )


def downgrade() -> None:
    op.drop_table("trade_details")
    op.drop_table("activities")
    op.drop_table("fx_rates")
    op.drop_table("accounts")
    op.drop_table("portfolios")
