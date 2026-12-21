from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.accounting.distributions import Frequency, Pattern, frequency, pattern
from app.adapters.market.base import Listing, MarketProvider, ProviderQuote, ProviderSplit
from app.adapters.market.demo import LISTINGS, DemoProvider
from app.adapters.market.loader import load_provider


class TinyProvider(MarketProvider):
    key = "tiny"
    name = "Tiny"
    example = "TINY"

    def lookup(self, symbol: str) -> list[Listing]:
        return []

    def quotes(self, provider_symbols: Sequence[str]) -> dict[str, ProviderQuote]:
        return {}


class NotAProvider:
    pass


def test_demo_is_built_in() -> None:
    assert isinstance(load_provider("demo"), DemoProvider)


def test_a_provider_loads_from_a_module_path_outside_the_app() -> None:
    assert isinstance(load_provider("tests.test_market_providers:TinyProvider"), TinyProvider)


@pytest.mark.parametrize("spec", ["", "acme", "tests.test_market_providers", ":TinyProvider"])
def test_a_spec_that_is_not_demo_or_module_and_class_is_refused(spec: str) -> None:
    with pytest.raises(ValueError, match="'demo' or 'module:Class'"):
        load_provider(spec)


def test_a_class_that_is_not_a_provider_is_refused() -> None:
    with pytest.raises(TypeError):
        load_provider("tests.test_market_providers:NotAProvider")


def test_demo_quotes_are_fixed_and_differ_between_instruments() -> None:
    demo = DemoProvider()
    symbols = ["DEMO:MAPL@USD", "DEMO:MAPL@CAD"]
    quotes = demo.quotes(symbols)
    assert quotes == demo.quotes(symbols)
    assert quotes["DEMO:MAPL@USD"] != quotes["DEMO:MAPL@CAD"]


def test_demo_history_does_not_depend_on_the_window() -> None:
    demo = DemoProvider()
    wide = demo.history("DEMO:MAPL@USD", "2026-03-02", "2026-03-13")
    narrow = demo.history("DEMO:MAPL@USD", "2026-03-04", "2026-03-05")
    assert [bar for bar in wide if bar.date in {"2026-03-04", "2026-03-05"}] == narrow


def test_demo_history_skips_weekends() -> None:
    bars = DemoProvider().history("DEMO:MAPL@USD", "2026-03-06", "2026-03-09")
    assert [bar.date for bar in bars] == ["2026-03-06", "2026-03-09"]


def test_demo_bars_are_coherent() -> None:
    for bar in DemoProvider().history("DEMO:SPRC@CAD", "2026-01-01", "2026-03-31"):
        assert bar.open is not None and bar.high is not None and bar.low is not None
        assert bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high


def test_the_demo_quote_is_the_latest_close() -> None:
    demo = DemoProvider()
    today = datetime.now(UTC).date()
    bars = demo.history("DEMO:MAPL@USD", (today - timedelta(days=7)).isoformat(), today.isoformat())
    quote = demo.quotes(["DEMO:MAPL@USD"])["DEMO:MAPL@USD"]
    assert (quote.price, quote.previous_close) == (bars[-1].close, bars[-2].close)


def test_demo_dividends_do_not_depend_on_the_window() -> None:
    demo = DemoProvider()
    wide = demo.dividends("DEMO:MAPL@USD", "2020-01-01", "2026-12-31")
    narrow = demo.dividends("DEMO:MAPL@USD", "2024-01-01", "2024-12-31")
    assert [paid for paid in wide if paid.ex_date.startswith("2024")] == narrow


@pytest.mark.parametrize(
    ("provider_symbol", "cadence", "steadiness"),
    [
        ("DEMO:MAPL@USD", Frequency.QUARTERLY, Pattern.STABLE),
        ("DEMO:SPRC@CAD", Frequency.MONTHLY, Pattern.VARIABLE),
    ],
)
def test_demo_dividends_have_a_cadence(
    provider_symbol: str, cadence: Frequency, steadiness: Pattern
) -> None:
    paid = DemoProvider().dividends(provider_symbol, "2024-01-01", "2025-12-31")
    assert frequency([dividend.ex_date for dividend in paid]) == cadence
    assert pattern([dividend.amount for dividend in paid]) == steadiness
    assert all(dividend.currency == provider_symbol[-3:] for dividend in paid)


def test_demo_elmwood_pays_no_dividends() -> None:
    assert DemoProvider().dividends("DEMO:ELMW@USD", "2010-01-01", "2026-12-31") == []


def test_demo_reports_the_maple_split_for_both_listings() -> None:
    demo = DemoProvider()
    for provider_symbol in ("DEMO:MAPL@USD", "DEMO:MAPL@CAD"):
        assert demo.splits(provider_symbol, "2010-01-01", "2026-12-31") == [
            ProviderSplit("2025-06-16", Decimal(1), Decimal(2))
        ]
        assert demo.splits(provider_symbol, "2025-06-17", "2026-12-31") == []
    assert demo.splits("DEMO:BRCH@CAD", "2010-01-01", "2026-12-31") == []


def test_demo_profiles_name_the_exchange_of_each_listing() -> None:
    demo = DemoProvider()

    usd = demo.profile("DEMO:MAPL@USD")
    cad = demo.profile("DEMO:MAPL@CAD")

    assert usd is not None and cad is not None
    assert (usd.exchange, cad.exchange) == ("NYSE", "TSX")
    assert usd.sector == cad.sector == "Energy"
    assert all(demo.profile(provider_symbol) for provider_symbol in LISTINGS)
