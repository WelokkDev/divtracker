"""Instruments, provider symbols, quotes, and watchlists."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "instruments",
        sa.Column("symbol_id", sa.String(), primary_key=True),
        sa.Column("symbol", sa.String(), nullable=False),
        sa.Column("currency", sa.String(), nullable=False),
        sa.Column("display_name", sa.String()),
        sa.CheckConstraint("symbol ~ '^[A-Z0-9.-]+$'"),
        sa.CheckConstraint("currency IN ('USD', 'CAD')"),
        sa.CheckConstraint("symbol_id = symbol || '_' || currency"),
    )
    op.create_table(
        "provider_symbols",
        sa.Column("provider", sa.String(), primary_key=True),
        sa.Column(
            "symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), primary_key=True
        ),
        sa.Column("provider_symbol", sa.String(), nullable=False),
        sa.UniqueConstraint("provider", "provider_symbol"),
    )
    op.create_index("ix_provider_symbols_symbol_id", "provider_symbols", ["symbol_id"])
    op.create_table(
        "quotes",
        sa.Column(
            "symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), primary_key=True
        ),
        sa.Column("price", sa.Numeric()),
        sa.Column("previous_close", sa.Numeric()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "watchlists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
    )
    op.create_table(
        "watchlist_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "watchlist_id",
            sa.Integer(),
            sa.ForeignKey("watchlists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("symbol_id", sa.String(), sa.ForeignKey("instruments.symbol_id"), nullable=False),
        sa.UniqueConstraint("watchlist_id", "symbol_id"),
    )
    op.create_index("ix_watchlist_items_symbol_id", "watchlist_items", ["symbol_id"])


def downgrade() -> None:
    op.drop_table("watchlist_items")
    op.drop_table("watchlists")
    op.drop_table("quotes")
    op.drop_table("provider_symbols")
    op.drop_table("instruments")
