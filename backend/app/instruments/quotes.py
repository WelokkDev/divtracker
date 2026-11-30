from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.adapters.market.base import MarketProvider
from app.db import upsert
from app.models import Quote


def relative_change(value: Decimal | None, base: Decimal | None) -> Decimal | None:
    """The change from `base` to `value` as a fraction to four places. Unknown without both."""
    if value is None or not base:
        return None
    return ((value - base) / base).quantize(Decimal("0.0001")) + 0


def refresh_quotes(session: Session, provider: MarketProvider, targets: Mapping[str, str]) -> int:
    """Store the latest quote for each `provider_symbol: symbol_id` in `targets`.

    A symbol the provider has no price for is stored without one, so a stale price never stands
    in for a missing one. Returns how many quotes had a price.
    """
    if not targets:
        return 0
    quotes = provider.quotes(list(targets))
    now = datetime.now(UTC)
    rows = [
        {
            "symbol_id": symbol_id,
            "price": quote.price if quote else None,
            "previous_close": quote.previous_close if quote else None,
            "updated_at": now,
        }
        for provider_symbol, symbol_id in targets.items()
        for quote in [quotes.get(provider_symbol)]
    ]
    upsert(session, Quote, rows, keys=["symbol_id"])
    return sum(1 for row in rows if row["price"] is not None)
