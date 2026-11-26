from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer
from sqlalchemy import Row, Select, select

from app.instruments.quotes import day_change
from app.models import Instrument, Quote

# Plain notation: `str(Decimal)` can give `1E-7`, which the frontend's decimal schema refuses.
PlainDecimal = Annotated[
    Decimal, PlainSerializer(lambda value: format(value, "f"), return_type=str)
]


_InstrumentColumns = tuple[str, str, str, str | None, Decimal | None, Decimal | None]


class InstrumentOut(BaseModel):
    symbol_id: str
    symbol: str
    currency: str
    display_name: str | None
    price: PlainDecimal | None
    change_pct: PlainDecimal | None


def instrument_select() -> Select[*_InstrumentColumns]:
    """Instruments with their quotes, the columns `instrument_out` reads."""
    return select(
        Instrument.symbol_id,
        Instrument.symbol,
        Instrument.currency,
        Instrument.display_name,
        Quote.price,
        Quote.previous_close,
    ).outerjoin(Quote, Quote.symbol_id == Instrument.symbol_id)


def instrument_out(row: Row[*_InstrumentColumns]) -> InstrumentOut:
    return InstrumentOut(
        symbol_id=row.symbol_id,
        symbol=row.symbol,
        currency=row.currency,
        display_name=row.display_name,
        price=row.price,
        change_pct=day_change(row.price, row.previous_close),
    )
