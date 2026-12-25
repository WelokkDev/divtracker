from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement
from sqlalchemy.orm import Session

from app.accounting.dates import plain_date
from app.instruments.identity import clean_symbol
from app.models import Activity

MAX_ID = 2**31 - 1
"""The largest integer primary key. An id outside `1..MAX_ID` is simply not found."""

NAME_MAX = 100


class NameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str


def clean_name(raw: str) -> str:
    name = raw.strip()
    if not 1 <= len(name) <= NAME_MAX or "\x00" in name:
        raise HTTPException(422, f"A name is 1 to {NAME_MAX} characters.")
    return name


def clean_ticker(raw: str) -> str:
    symbol = clean_symbol(raw)
    if symbol is None:
        raise HTTPException(422, "A ticker is 1 to 12 letters, digits, dots, or hyphens.")
    return symbol


def row_id(value: int, what: str) -> int:
    if not 0 < value <= MAX_ID:
        raise HTTPException(404, f"{what} not found")
    return value


def require[M](session: Session, model: type[M], value: int, what: str) -> M:
    """The `model` row with id `value`, or a 404 naming `what`."""
    row = session.get(model, row_id(value, what))
    if row is None:
        raise HTTPException(404, f"{what} not found")
    return row


def parse_ids(raw: str, field: str) -> list[int]:
    try:
        return [int(part) for part in raw.split(",")]
    except ValueError as exc:
        raise HTTPException(422, f"`{field}` must be ids, comma separated.") from exc


def given_date(raw: str, field: str) -> str:
    try:
        return plain_date(raw, field)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def entry_date(raw: str, field: str, today: str, what: str) -> str:
    """`what` names the activity in the refusal, such as "A trade"."""
    day = given_date(raw, field)
    if day > today:
        raise HTTPException(422, f"{what} cannot be dated after today.")
    return day


def activity_filters(
    from_: str | None, to: str | None, accounts: str | None
) -> list[ColumnElement[bool]]:
    """The inclusive date range and the comma-separated `accounts` shared by activity lists."""
    where: list[ColumnElement[bool]] = []
    if from_ is not None:
        where.append(Activity.effective_date >= given_date(from_, "from"))
    if to is not None:
        where.append(Activity.effective_date <= given_date(to, "to"))
    if accounts is not None:
        where.append(Activity.account_id.in_(parse_ids(accounts, "accounts")))
    return where
