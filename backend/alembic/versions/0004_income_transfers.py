"""Income and securities transfers.

Downgrading deletes every income and transfer activity with its detail.
"""

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"

PLAIN_DATE = "~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"
TRADES = ("BUY", "SELL")
INCOME = (
    "DIVIDEND",
    "DISTRIBUTION",
    "RETURN_OF_CAPITAL",
    "STOCK_DIVIDEND",
    "PAYMENT_IN_LIEU",
    "INTEREST",
    "OTHER_INCOME",
)
TRANSFERS = ("TRANSFER_IN", "TRANSFER_OUT")
EVENT_TYPE_CHECK = "activities_event_type_check"
SYMBOL_CHECK = "activities_symbol_check"


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(f"'{value}'" for value in values)})"


def _magnitude(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} >= 0 AND {column} < 'Infinity'")


def _positive(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"{column} > 0 AND {column} < 'Infinity'")


def _currency(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(_in(column, ("USD", "CAD")))


def _together(first: str, second: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"({first} IS NULL) = ({second} IS NULL)")


def _detail(
    table: str, event_types: tuple[str, ...], *items: sa.Column[Any] | sa.CheckConstraint
) -> None:
    op.create_table(
        table,
        sa.Column("activity_id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(), nullable=False),
        *items,
        sa.ForeignKeyConstraint(
            ["activity_id", "event_type"], ["activities.id", "activities.event_type"]
        ),
        sa.CheckConstraint(_in("event_type", event_types)),
    )


def _set_event_types(values: tuple[str, ...]) -> None:
    op.drop_constraint(EVENT_TYPE_CHECK, "activities", type_="check")
    op.create_check_constraint(EVENT_TYPE_CHECK, "activities", _in("event_type", values))


INCOME_SHAPES = (
    "event_type NOT IN ('DISTRIBUTION', 'DIVIDEND', 'PAYMENT_IN_LIEU') OR ("
    "currency IS NOT NULL AND (gross_amount IS NOT NULL OR net_amount IS NOT NULL)"
    " AND amount IS NULL AND quantity IS NULL AND reported_value_amount IS NULL"
    " AND cash_in_lieu_amount IS NULL)",
    "event_type <> 'RETURN_OF_CAPITAL' OR ("
    "currency IS NOT NULL AND amount IS NOT NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND withholding_tax_amount IS NULL"
    " AND quantity IS NULL AND reported_value_amount IS NULL AND cash_in_lieu_amount IS NULL)",
    "event_type <> 'STOCK_DIVIDEND' OR ("
    "quantity IS NOT NULL AND currency IS NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND amount IS NULL"
    " AND withholding_tax_amount IS NULL AND per_share_rate IS NULL"
    " AND ex_date IS NULL AND pay_date IS NULL)",
    "event_type NOT IN ('INTEREST', 'OTHER_INCOME') OR ("
    "currency IS NOT NULL AND amount IS NOT NULL"
    " AND gross_amount IS NULL AND net_amount IS NULL AND per_share_rate IS NULL"
    " AND ex_date IS NULL AND pay_date IS NULL AND quantity IS NULL"
    " AND reported_value_amount IS NULL AND cash_in_lieu_amount IS NULL)",
)


def upgrade() -> None:
    _set_event_types(TRADES + INCOME + TRANSFERS)
    op.alter_column("activities", "symbol_id", nullable=True)
    op.create_check_constraint(
        SYMBOL_CHECK,
        "activities",
        "symbol_id IS NOT NULL OR event_type IN ('INTEREST', 'OTHER_INCOME')",
    )
    amounts = (
        "gross_amount",
        "net_amount",
        "amount",
        "withholding_tax_amount",
        "per_share_rate",
        "reported_value_amount",
        "cash_in_lieu_amount",
    )
    currencies = (
        "currency",
        "withholding_tax_currency",
        "reported_value_currency",
        "cash_in_lieu_currency",
    )
    _detail(
        "income_details",
        INCOME,
        sa.Column("currency", sa.String()),
        sa.Column("gross_amount", sa.Numeric()),
        sa.Column("net_amount", sa.Numeric()),
        sa.Column("amount", sa.Numeric()),
        sa.Column("withholding_tax_amount", sa.Numeric()),
        sa.Column("withholding_tax_currency", sa.String()),
        sa.Column("per_share_rate", sa.Numeric()),
        sa.Column("ex_date", sa.String()),
        sa.Column("pay_date", sa.String()),
        sa.Column("quantity", sa.Numeric()),
        sa.Column("reported_value_amount", sa.Numeric()),
        sa.Column("reported_value_currency", sa.String()),
        sa.Column("cash_in_lieu_amount", sa.Numeric()),
        sa.Column("cash_in_lieu_currency", sa.String()),
        sa.Column("fx_rate_to_cad", sa.Numeric()),
        sa.Column("fx_rate_source", sa.String()),
        *(_magnitude(column) for column in amounts),
        _positive("quantity"),
        _positive("fx_rate_to_cad"),
        *(_currency(column) for column in currencies),
        _together("withholding_tax_amount", "withholding_tax_currency"),
        _together("reported_value_amount", "reported_value_currency"),
        _together("cash_in_lieu_amount", "cash_in_lieu_currency"),
        sa.CheckConstraint(f"ex_date {PLAIN_DATE}"),
        sa.CheckConstraint(f"pay_date {PLAIN_DATE}"),
        _together("fx_rate_to_cad", "fx_rate_source"),
        sa.CheckConstraint("fx_rate_to_cad IS NULL OR currency IS NOT NULL"),
        sa.CheckConstraint("fx_rate_source IN ('reported', 'market')"),
        *(sa.CheckConstraint(shape) for shape in INCOME_SHAPES),
    )
    _detail(
        "transfer_details",
        TRANSFERS,
        sa.Column("quantity", sa.Numeric(), nullable=False),
        sa.Column("transferred_basis_amount", sa.Numeric()),
        sa.Column("transferred_basis_currency", sa.String()),
        sa.Column("original_acquisition_date", sa.String()),
        sa.Column("counterparty_reference", sa.String()),
        sa.Column("reported_market_value_amount", sa.Numeric()),
        sa.Column("reported_market_value_currency", sa.String()),
        _positive("quantity"),
        _magnitude("transferred_basis_amount"),
        _magnitude("reported_market_value_amount"),
        _currency("transferred_basis_currency"),
        _currency("reported_market_value_currency"),
        _together("transferred_basis_amount", "transferred_basis_currency"),
        _together("reported_market_value_amount", "reported_market_value_currency"),
        sa.CheckConstraint(f"original_acquisition_date {PLAIN_DATE}"),
        sa.CheckConstraint(
            "counterparty_reference = btrim(counterparty_reference)"
            " AND length(counterparty_reference) BETWEEN 1 AND 200"
        ),
    )


def downgrade() -> None:
    op.drop_table("transfer_details")
    op.drop_table("income_details")
    op.execute(f"DELETE FROM activities WHERE NOT {_in('event_type', TRADES)}")
    op.drop_constraint(SYMBOL_CHECK, "activities", type_="check")
    op.alter_column("activities", "symbol_id", nullable=False)
    _set_event_types(TRADES)
