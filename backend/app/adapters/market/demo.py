"""Synthetic market data for six fictional companies. Never touches the network."""

import hashlib
from collections.abc import Sequence
from decimal import Decimal

from app.adapters.market.base import Listing, MarketProvider, ProviderQuote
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


def _quote(listing: Listing) -> ProviderQuote:
    symbol_id = make_symbol_id(listing.symbol, listing.currency)
    price = (10 + 100 * _fraction(symbol_id)).quantize(CENT)
    change = (_fraction(f"{symbol_id} change") - Decimal("0.5")) * Decimal("0.04")
    return ProviderQuote(price=price, previous_close=(price * (1 + change)).quantize(CENT))


class DemoProvider(MarketProvider):
    key = "demo"
    name = "Demo"
    example = "MAPL"
    synthetic = True

    def lookup(self, symbol: str) -> list[Listing]:
        return [listing for listing in LISTINGS.values() if listing.symbol == symbol]

    def quotes(self, provider_symbols: Sequence[str]) -> dict[str, ProviderQuote]:
        return {ps: _quote(LISTINGS[ps]) for ps in provider_symbols if ps in LISTINGS}
