"""Every market data provider must pass these.

They run against `demo` unless MARKET_PROVIDER is set in the environment:

    MARKET_PROVIDER=module:Class uv run pytest tests/test_provider_contract.py
"""

import os
import re
from decimal import Decimal

import pytest

from app.adapters.market.base import Listing, MarketProvider
from app.adapters.market.loader import load_provider

SYMBOL = re.compile(r"^[A-Z0-9.-]+$")  # the instruments table CHECK
UNKNOWN = "ZZZZZZZZ"


@pytest.fixture(scope="module")
def provider() -> MarketProvider:
    return load_provider(os.environ.get("MARKET_PROVIDER", "demo"))


@pytest.fixture(scope="module")
def listings(provider: MarketProvider) -> list[Listing]:
    return provider.lookup(provider.example)


def test_provider_names_itself(provider: MarketProvider) -> None:
    assert provider.key
    assert provider.name
    assert provider.example


def test_the_example_ticker_has_listings(listings: list[Listing]) -> None:
    assert listings


def test_listings_are_canonical(listings: list[Listing]) -> None:
    for listing in listings:
        assert SYMBOL.match(listing.symbol)
        assert listing.currency in {"USD", "CAD"}
        assert listing.provider_symbol
        assert listing.name is None or listing.name.strip()


def test_one_listing_per_symbol_and_currency(listings: list[Listing]) -> None:
    keys = [(listing.symbol, listing.currency) for listing in listings]
    assert len(keys) == len(set(keys))


def test_each_listing_has_its_own_provider_symbol(listings: list[Listing]) -> None:
    provider_symbols = [listing.provider_symbol for listing in listings]
    assert len(provider_symbols) == len(set(provider_symbols))


def test_a_listing_is_found_again_by_its_own_symbol(
    provider: MarketProvider, listings: list[Listing]
) -> None:
    """A provider suffix left on the symbol (`ENB.TO`) would not be found again."""
    for listing in listings:
        found = {(f.symbol, f.currency, f.provider_symbol) for f in provider.lookup(listing.symbol)}
        assert (listing.symbol, listing.currency, listing.provider_symbol) in found


def test_an_unknown_ticker_has_no_listings(provider: MarketProvider) -> None:
    assert provider.lookup(UNKNOWN) == []


def test_quotes_are_positive_decimals(provider: MarketProvider, listings: list[Listing]) -> None:
    wanted = [listing.provider_symbol for listing in listings]
    quotes = provider.quotes(wanted)
    assert quotes
    assert set(quotes) <= set(wanted)
    for quote in quotes.values():
        assert isinstance(quote.price, Decimal)
        assert quote.price > 0
        if quote.previous_close is not None:
            assert isinstance(quote.previous_close, Decimal)
            assert quote.previous_close > 0


def test_a_symbol_without_a_price_is_left_out(
    provider: MarketProvider, listings: list[Listing]
) -> None:
    wanted = [listing.provider_symbol for listing in listings]
    assert provider.quotes([UNKNOWN]) == {}
    assert provider.quotes([*wanted, UNKNOWN]).keys() == provider.quotes(wanted).keys()
