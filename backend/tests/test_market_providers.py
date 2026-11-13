from collections.abc import Sequence

import pytest

from app.adapters.market.base import Listing, MarketProvider, ProviderQuote
from app.adapters.market.demo import DemoProvider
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
