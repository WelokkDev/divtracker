"""Every market data provider must pass these.

They run against `demo` unless MARKET_PROVIDER is set in the environment:

    MARKET_PROVIDER=module:Class uv run pytest tests/test_provider_contract.py
"""

import os
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from app.adapters.market.base import (
    Capability,
    Listing,
    MarketProvider,
    ProviderBar,
    ProviderDividend,
    ProviderProfile,
    ProviderSplit,
)
from app.adapters.market.loader import load_provider
from app.instruments.corporate_actions import SPLITS_START

SYMBOL = re.compile(r"^[A-Z0-9.-]+$")  # the instruments table CHECK
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
CURRENCY = re.compile(r"[A-Z]{3}")
UNKNOWN = "ZZZZZZZZ"
WINDOW_START = "2024-01-02"
WINDOW_END = "2024-03-28"
A_WEEKEND = ("2024-03-30", "2024-03-31")
DIVIDEND_START = "2023-01-01"
DIVIDEND_END = "2024-12-31"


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


@pytest.fixture(scope="module")
def with_history(provider: MarketProvider) -> MarketProvider:
    if Capability.HISTORY in provider.lacks:
        pytest.skip("this provider declares it has no history")
    return provider


@pytest.fixture(scope="module")
def bars(with_history: MarketProvider, listings: list[Listing]) -> list[ProviderBar]:
    return with_history.history(listings[0].provider_symbol, WINDOW_START, WINDOW_END)


def test_history_is_in_the_window_oldest_first_one_per_date(bars: list[ProviderBar]) -> None:
    assert bars
    dates = [bar.date for bar in bars]
    assert all(DATE.fullmatch(day) for day in dates)
    assert dates == sorted(set(dates))
    assert dates[0] >= WINDOW_START and dates[-1] <= WINDOW_END


def test_history_prices_are_positive_decimals(bars: list[ProviderBar]) -> None:
    for bar in bars:
        assert isinstance(bar.close, Decimal)
        assert bar.close.is_finite() and bar.close > 0
        for value in (bar.open, bar.high, bar.low, bar.adj_close):
            assert value is None or (isinstance(value, Decimal) and value.is_finite())
        assert bar.volume is None or isinstance(bar.volume, int)


def test_history_includes_both_ends_of_its_window(
    with_history: MarketProvider, listings: list[Listing], bars: list[ProviderBar]
) -> None:
    day = bars[len(bars) // 2].date
    found = with_history.history(listings[0].provider_symbol, day, day)
    assert [bar.date for bar in found] == [day]


def test_a_window_without_trading_has_no_history(
    with_history: MarketProvider, listings: list[Listing]
) -> None:
    assert with_history.history(listings[0].provider_symbol, *A_WEEKEND) == []


def test_an_unknown_ticker_has_no_history(with_history: MarketProvider) -> None:
    assert with_history.history(UNKNOWN, WINDOW_START, WINDOW_END) == []


@pytest.fixture(scope="module")
def with_dividends(provider: MarketProvider) -> MarketProvider:
    if Capability.DIVIDENDS in provider.lacks:
        pytest.skip("this provider declares it has no dividends")
    return provider


@pytest.fixture(scope="module")
def dividends(with_dividends: MarketProvider, listings: list[Listing]) -> list[ProviderDividend]:
    return with_dividends.dividends(listings[0].provider_symbol, DIVIDEND_START, DIVIDEND_END)


def test_the_example_pays_dividends_in_the_window_oldest_first_one_per_date(
    dividends: list[ProviderDividend],
) -> None:
    assert dividends
    dates = [dividend.ex_date for dividend in dividends]
    assert all(DATE.fullmatch(day) for day in dates)
    assert dates == sorted(set(dates))
    assert dates[0] >= DIVIDEND_START and dates[-1] <= DIVIDEND_END


def test_dividends_are_positive_decimals_in_a_currency(dividends: list[ProviderDividend]) -> None:
    for dividend in dividends:
        assert isinstance(dividend.amount, Decimal)
        assert dividend.amount.is_finite() and dividend.amount > 0
        assert CURRENCY.fullmatch(dividend.currency)
        assert dividend.pay_date is None or DATE.fullmatch(dividend.pay_date)


def test_an_unknown_ticker_has_no_dividends(with_dividends: MarketProvider) -> None:
    assert with_dividends.dividends(UNKNOWN, DIVIDEND_START, DIVIDEND_END) == []


@pytest.fixture(scope="module")
def with_splits(provider: MarketProvider) -> MarketProvider:
    if Capability.SPLITS in provider.lacks:
        pytest.skip("this provider declares it has no splits")
    return provider


@pytest.fixture(scope="module")
def today() -> str:
    return datetime.now(UTC).date().isoformat()


@pytest.fixture(scope="module")
def splits(with_splits: MarketProvider, listings: list[Listing], today: str) -> list[ProviderSplit]:
    return with_splits.splits(listings[0].provider_symbol, SPLITS_START, today)


def test_splits_are_in_the_window_oldest_first_one_per_date(
    splits: list[ProviderSplit], today: str
) -> None:
    dates = [split.ex_date for split in splits]
    assert all(DATE.fullmatch(day) for day in dates)
    assert dates == sorted(set(dates))
    assert all(SPLITS_START <= day <= today for day in dates)


def test_split_shares_are_positive_unequal_decimals(splits: list[ProviderSplit]) -> None:
    for split in splits:
        for shares in (split.old_shares, split.new_shares):
            assert isinstance(shares, Decimal)
            assert shares.is_finite() and shares > 0
        assert split.old_shares != split.new_shares


def test_an_unknown_ticker_has_no_splits(with_splits: MarketProvider, today: str) -> None:
    assert with_splits.splits(UNKNOWN, SPLITS_START, today) == []


def test_closes_are_on_todays_share_basis(
    with_history: MarketProvider, listings: list[Listing], splits: list[ProviderSplit]
) -> None:
    """A close left on the old basis would jump by the split's ratio on its ex-date."""
    compared = 0
    for split in splits:
        week_before = (date.fromisoformat(split.ex_date) - timedelta(days=7)).isoformat()
        bars = with_history.history(listings[0].provider_symbol, week_before, split.ex_date)
        before = [bar.close for bar in bars if bar.date < split.ex_date]
        on = [bar.close for bar in bars if bar.date == split.ex_date]
        if not before or not on:
            continue
        jump = (on[0] / before[-1]).ln().copy_abs()
        assert jump < (split.new_shares / split.old_shares).ln().copy_abs() / 2, split
        compared += 1
    if not compared:
        pytest.skip("the example has no split with a close on both sides of its ex-date")


@pytest.fixture(scope="module")
def with_profile(provider: MarketProvider) -> MarketProvider:
    if Capability.PROFILE in provider.lacks:
        pytest.skip("this provider declares it has no profiles")
    return provider


def test_profiles_are_well_formed(with_profile: MarketProvider, listings: list[Listing]) -> None:
    for listing in listings:
        profile = with_profile.profile(listing.provider_symbol)
        assert isinstance(profile, ProviderProfile)
        if profile.expense_ratio is not None:
            assert isinstance(profile.expense_ratio, Decimal)
            assert 0 <= profile.expense_ratio < 1
        assert profile.inception_date is None or DATE.fullmatch(profile.inception_date)
        assert profile.website is None or profile.website.startswith(("https://", "http://"))


def test_an_unknown_ticker_has_no_profile(with_profile: MarketProvider) -> None:
    assert with_profile.profile(UNKNOWN) is None


@pytest.fixture(scope="module")
def with_fx(provider: MarketProvider) -> MarketProvider:
    if Capability.FX in provider.lacks:
        pytest.skip("this provider declares it has no FX rates")
    return provider


def test_usd_cad_closes_are_in_the_window_oldest_first_one_per_date(
    with_fx: MarketProvider,
) -> None:
    rates = with_fx.fx_rates("USD", "CAD", WINDOW_START, WINDOW_END)

    assert rates
    dates = [rate.date for rate in rates]
    assert all(DATE.fullmatch(day) for day in dates)
    assert dates == sorted(set(dates))
    assert dates[0] >= WINDOW_START and dates[-1] <= WINDOW_END
    for rate in rates:
        assert isinstance(rate.close, Decimal)
        assert Decimal("0.5") < rate.close < Decimal(3)


def test_an_unknown_pair_has_no_fx_rates(with_fx: MarketProvider) -> None:
    assert with_fx.fx_rates("ZZZ", "QQQ", WINDOW_START, WINDOW_END) == []
