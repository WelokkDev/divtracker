from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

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
