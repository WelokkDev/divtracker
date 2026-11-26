"""Synthetic market data for six fictional companies. Never touches the network."""

import hashlib
import math
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.adapters.market.base import Listing, MarketProvider, ProviderBar, ProviderQuote
from app.instruments.identity import make_symbol_id

CENT = Decimal("0.01")

COMPANIES = {
    "MAPL": ("Maple Pipelines", ("USD", "CAD")),
    "BRCH": ("Birch Bank", ("CAD",)),
    "CDAR.B": ("Cedar Telecom Class B", ("CAD",)),
    "OAKU": ("Oak Utilities", ("USD",)),
    "ELMW": ("Elmwood Insurance", ("USD",)),
    "SPRC": ("Spruce Energy Income Fund", ("CAD",)),
}

# Provider symbols look nothing like canonical ones, so one shown in the UI would stand out.
LISTINGS = {
    f"DEMO:{symbol}@{currency}": Listing(symbol, currency, f"DEMO:{symbol}@{currency}", name)
    for symbol, (name, currencies) in COMPANIES.items()
    for currency in currencies
}


def _fraction(text: str) -> Decimal:
    """A fixed number in [0, 1) derived from `text`."""
    digest = hashlib.sha256(text.encode()).digest()
    return Decimal(int.from_bytes(digest[:4])) / 2**32


def _close(symbol_id: str, day: date) -> Decimal:
    """A made-up close that depends only on the instrument and the day."""
    base = 10 + 100 * float(_fraction(symbol_id))
    phase = math.tau * float(_fraction(f"{symbol_id} phase"))
    n = day.toordinal()
    drift = (
        0.25 * math.sin(n / 900 + phase)
        + 0.10 * math.sin(n / 140 + 2 * phase)
        + 0.04 * math.sin(n / 23 + 3 * phase)
    )
    noise = (float(_fraction(f"{symbol_id} {day}")) - 0.5) * 0.02
    return Decimal(base * (1 + drift + noise)).quantize(CENT)


def _bar(symbol_id: str, day: date) -> ProviderBar:
    def share(label: str) -> Decimal:
        return _fraction(f"{symbol_id} {day} {label}") * CENT

    close = _close(symbol_id, day)
    open_ = close * (1 + share("open") - CENT / 2)
    return ProviderBar(
        date=day.isoformat(),
        close=close,
        open=open_.quantize(CENT),
        high=(max(open_, close) * (1 + share("high"))).quantize(CENT),
        low=(min(open_, close) * (1 - share("low"))).quantize(CENT),
        adj_close=close,
        volume=50_000 + int(_fraction(f"{symbol_id} {day} volume") * 950_000),
    )


def _last_weekday(day: date) -> date:
    return day - timedelta(days=max(day.weekday() - 4, 0))


def _quote(listing: Listing, today: date) -> ProviderQuote:
    symbol_id = make_symbol_id(listing.symbol, listing.currency)
    last = _last_weekday(today)
    previous = _last_weekday(last - timedelta(days=1))
    return ProviderQuote(price=_close(symbol_id, last), previous_close=_close(symbol_id, previous))


class DemoProvider(MarketProvider):
    key = "demo"
    name = "Demo"
    example = "MAPL"
    synthetic = True

    def lookup(self, symbol: str) -> list[Listing]:
        return [listing for listing in LISTINGS.values() if listing.symbol == symbol]

    def quotes(self, provider_symbols: Sequence[str]) -> dict[str, ProviderQuote]:
        today = datetime.now(UTC).date()
        return {ps: _quote(LISTINGS[ps], today) for ps in provider_symbols if ps in LISTINGS}

    def history(self, provider_symbol: str, start: str, end: str) -> list[ProviderBar]:
        listing = LISTINGS.get(provider_symbol)
        if listing is None:
            return []
        symbol_id = make_symbol_id(listing.symbol, listing.currency)
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        days = (first + timedelta(days=n) for n in range((last - first).days + 1))
        return [_bar(symbol_id, day) for day in days if day.weekday() < 5]
