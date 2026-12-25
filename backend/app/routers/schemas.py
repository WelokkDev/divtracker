import re
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer
from pydantic_core import PydanticCustomError
from sqlalchemy import Row, Select, case, select
from sqlalchemy.orm import Session

from app.accounting.decimals import relative_change
from app.accounting.distributions import ttm_paid, ttm_yield
from app.activity.writer import void
from app.instruments.dividends import trailing_dividends
from app.models import Instrument, Quote
from app.routers.inputs import MAX_ID

# Plain notation: `str(Decimal)` can give `1E-7`, which the frontend's decimal schema refuses.
PlainDecimal = Annotated[
    Decimal, PlainSerializer(lambda value: format(value, "f"), return_type=str)
]

_DECIMAL_TEXT = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def _decimal_text(value: object) -> object:
    if not isinstance(value, str) or not _DECIMAL_TEXT.fullmatch(value.strip()):
        raise PydanticCustomError(
            "decimal_text", 'Send a number as a string of digits, such as "12.50".'
        )
    return value.strip()


DecimalIn = Annotated[Decimal, BeforeValidator(_decimal_text)]
"""A request amount. A JSON number is refused: it would pass through a float and lose digits."""
PositiveIn = Annotated[DecimalIn, Field(gt=0)]
MagnitudeIn = Annotated[DecimalIn, Field(ge=0)]


class DeleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: list[int] = []
    all: bool = False


class DeletedOut(BaseModel):
    deleted: int


def delete_activities(session: Session, body: DeleteIn, event_types: Iterable[str]) -> DeletedOut:
    """Voids the activities: they are kept and count for nothing. Ids that are unknown, of
    another type, or already voided are skipped."""
    ids = None if body.all else [id_ for id_ in body.ids if 0 < id_ <= MAX_ID]
    deleted = void(session, ids, event_types, datetime.now(UTC))
    session.commit()
    return DeletedOut(deleted=deleted)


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
