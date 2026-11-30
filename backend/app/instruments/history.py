import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import batched

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.adapters.market.base import Capability, MarketProvider
from app.db import upsert
from app.models import PriceHistory

HISTORY_START = "2010-01-01"
_BATCH_SIZE = 1000  # a statement is capped at 65,535 parameters
_TRAILING_DAYS = {"1M": 30, "3M": 90, "6M": 180, "1Y": 365}
_PLAIN_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def utc_today() -> str:
    return datetime.now(UTC).date().isoformat()


def positive(value: Decimal | None) -> Decimal | None:
    """`value` if it can be a price or an amount. A NaN, zero, or negative value means unknown."""
    return value if value is not None and value.is_finite() and value > 0 else None


def top_up_history(
    session: Session, provider: MarketProvider, symbol_id: str, provider_symbol: str, today: str
) -> int:
    """Store new bars for one instrument and return how many were written.

    The latest stored bar is fetched again because it may have been stored mid-session. A fetch
    that returns bars replaces those from any other provider, so a series never mixes sources.
    """
    if Capability.HISTORY in provider.lacks:
        return 0
    latest = session.scalar(
        select(func.max(PriceHistory.date)).where(
            PriceHistory.symbol_id == symbol_id, PriceHistory.provider == provider.key
        )
    )
    rows = {
        bar.date: {
            "symbol_id": symbol_id,
            "date": bar.date,
            "open": positive(bar.open),
            "high": positive(bar.high),
            "low": positive(bar.low),
            "close": close,
            "adj_close": positive(bar.adj_close),
            "volume": bar.volume,
            "provider": provider.key,
        }
        for bar in provider.history(provider_symbol, latest or HISTORY_START, today)
        if (close := positive(bar.close)) is not None
    }
    if not rows:
        return 0
    session.execute(
        delete(PriceHistory).where(
            PriceHistory.symbol_id == symbol_id, PriceHistory.provider != provider.key
        )
    )
    for batch in batched(rows.values(), _BATCH_SIZE, strict=False):
        upsert(session, PriceHistory, batch, keys=["symbol_id", "date"])
    return len(rows)


def plain_date(value: str, field: str) -> str:
    try:
        if _PLAIN_DATE.fullmatch(value):
            date.fromisoformat(value)
            return value
    except ValueError:
        pass
    raise ValueError(f"`{field}` must be a calendar date formatted YYYY-MM-DD.")


def history_window(
    range_: str, from_: str | None, to: str | None, today: str
) -> tuple[str | None, str | None]:
    """Inclusive `(lower, upper)` bounds, `None` meaning unbounded.

    A custom `from_` and `to` pair overrides `range_`. An unrecognized `range_` applies no bound.
    Raises `ValueError` for a half pair, a malformed date, or a reversed pair.
    """
    if from_ is not None or to is not None:
        if from_ is None or to is None:
            raise ValueError("A custom range needs both `from` and `to`, formatted YYYY-MM-DD.")
        lower, upper = plain_date(from_, "from"), plain_date(to, "to")
        if lower > upper:
            raise ValueError("`from` must be on or before `to`.")
        return lower, upper
    preset = range_.strip().upper()
    if preset in _TRAILING_DAYS:
        start = date.fromisoformat(today) - timedelta(days=_TRAILING_DAYS[preset])
        return start.isoformat(), None
    if preset == "MTD":
        return f"{today[:7]}-01", None
    if preset == "YTD":
        return f"{today[:4]}-01-01", None
    return None, None
