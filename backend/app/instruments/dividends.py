from collections import defaultdict
from collections.abc import Collection
from decimal import Decimal

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from app.accounting.dates import plain_date
from app.accounting.decimals import positive
from app.accounting.distributions import ttm_window
from app.adapters.market.base import Capability, MarketProvider
from app.db import upsert
from app.instruments.history import HISTORY_START
from app.models import DividendHistory


def store_dividends(
    session: Session, provider: MarketProvider, symbol_id: str, provider_symbol: str, today: str
) -> int:
    """Store one instrument's whole dividend series and return how many were written.

    A fetch that returns dividends replaces those from other providers, and this provider's own
    from its earliest returned ex-date on. An ex-date returned with an unusable amount keeps what
    this provider stored for it. Raises on a date that is not a calendar date.
    """
    if Capability.DIVIDENDS in provider.lacks:
        return 0
    returned: set[str] = set()
    rows: dict[str, dict[str, object]] = {}
    for dividend in provider.dividends(provider_symbol, HISTORY_START, today):
        ex_date = plain_date(dividend.ex_date, "ex_date")
        if not HISTORY_START <= ex_date <= today:
            continue
        returned.add(ex_date)
        amount = positive(dividend.amount)
        if amount is None:
            continue
        rows[ex_date] = {
            "symbol_id": symbol_id,
            "ex_date": ex_date,
            "pay_date": None
            if dividend.pay_date is None
            else plain_date(dividend.pay_date, "pay_date"),
            "amount": amount,
            "currency": dividend.currency,
            "provider": provider.key,
        }
    if not rows:
        return 0
    session.execute(
        delete(DividendHistory).where(
            DividendHistory.symbol_id == symbol_id,
            or_(
                DividendHistory.provider != provider.key,
                and_(
                    DividendHistory.ex_date >= min(returned),
                    DividendHistory.ex_date.not_in(returned),
                ),
            ),
        )
    )
    upsert(session, DividendHistory, list(rows.values()), keys=["symbol_id", "ex_date"])
    return len(rows)


def trailing_dividends(
    session: Session, symbol_ids: Collection[str], today: str
) -> dict[str, list[tuple[Decimal, str]]]:
    """Each instrument's `(amount, currency)` dividends in the trailing year, in one query."""
    start, end = ttm_window(today)
    rows = session.execute(
        select(DividendHistory.symbol_id, DividendHistory.amount, DividendHistory.currency).where(
            DividendHistory.symbol_id.in_(symbol_ids),
            DividendHistory.ex_date > start,
            DividendHistory.ex_date <= end,
        )
    )
    found: dict[str, list[tuple[Decimal, str]]] = defaultdict(list)
    for symbol_id, amount, currency in rows:
        found[symbol_id].append((amount, currency))
    return found
