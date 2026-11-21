from functools import lru_cache
from importlib import import_module

from app.adapters.market.base import MarketProvider
from app.adapters.market.demo import DemoProvider
from app.config import get_settings


def load_provider(spec: str) -> MarketProvider:
    """`demo`, or `module:Class` for a provider that lives outside the app."""
    if spec == "demo":
        return DemoProvider()
    module_name, _, class_name = spec.partition(":")
    if not module_name or not class_name:
        raise ValueError(f"MARKET_PROVIDER must be 'demo' or 'module:Class', got {spec!r}")
    cls = getattr(import_module(module_name), class_name)
    if not (isinstance(cls, type) and issubclass(cls, MarketProvider)):
        raise TypeError(f"{spec} is not a MarketProvider")
    return cls()


@lru_cache
def get_provider() -> MarketProvider:
    return load_provider(get_settings().market_provider)
