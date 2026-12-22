from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer
from sqlalchemy import Row, Select, case, select
from sqlalchemy.orm import Session

from app.accounting.decimals import relative_change
from app.accounting.distributions import ttm_paid, ttm_yield
from app.instruments.dividends import trailing_dividends
from app.models import Instrument, Quote

# Plain notation: `str(Decimal)` can give `1E-7`, which the frontend's decimal schema refuses.
PlainDecimal = Annotated[
    Decimal, PlainSerializer(lambda value: format(value, "f"), return_type=str)
]


_InstrumentColumns = tuple[str, str, str, str | None, bool, Decimal | None, Decimal | None]


class InstrumentOut(BaseModel):
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    active: bool
    price: PlainDecimal | None
    change_pct: PlainDecimal | None
    ttm_paid: PlainDecimal | None
    ttm_yield: PlainDecimal | None


def instrument_select() -> Select[*_InstrumentColumns]:
    """Instruments with their quotes, the columns `instruments_out` reads. An inactive
    instrument's price is unknown: what is stored stops at deactivation."""
    return select(
        Instrument.symbol_id,
        Instrument.symbol,
        Instrument.currency,
        Instrument.display_name,
        Instrument.active,
        case((Instrument.active, Quote.price)).label("price"),
        Quote.previous_close,
    ).outerjoin(Quote, Quote.symbol_id == Instrument.symbol_id)


def instruments_out(
    session: Session, rows: Sequence[Row[*_InstrumentColumns]], today: str
) -> list[InstrumentOut]:
    """Loads the trailing dividends of all `rows` in one query. An inactive instrument's
    trailing year is unknown."""
    trailing = trailing_dividends(session, [row.symbol_id for row in rows], today)
    paid = {
        row.symbol_id: ttm_paid(trailing.get(row.symbol_id, []), row.currency)
        if row.active
        else None
        for row in rows
    }
    return [
        InstrumentOut(
            symbol_id=row.symbol_id,
            symbol=row.symbol,
            currency=row.currency,
            display_name=row.display_name,
            active=row.active,
            price=row.price,
            change_pct=relative_change(row.price, row.previous_close),
            ttm_paid=paid[row.symbol_id],
            ttm_yield=ttm_yield(paid[row.symbol_id], row.price),
        )
        for row in rows
    ]
