from importlib import import_module

from app.adapters.market.base import MarketProvider
from app.adapters.market.demo import DemoProvider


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
