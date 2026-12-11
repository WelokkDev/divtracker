import re
from datetime import date

_PLAIN_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def plain_date(value: str, field: str) -> str:
    """`value` if it is a calendar date written `YYYY-MM-DD`. Raises `ValueError` naming `field`."""
    try:
        if _PLAIN_DATE.fullmatch(value):
            date.fromisoformat(value)
            return value
    except ValueError:
        pass
    raise ValueError(f"`{field}` must be a calendar date formatted YYYY-MM-DD.")
