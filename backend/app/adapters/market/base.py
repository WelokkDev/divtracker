"""The contract a market data provider implements.

The repo ships one provider, `demo`, with synthetic data. Real data comes from a provider you
write yourself and select with `MARKET_PROVIDER=module:Class`; it must pass
`tests/test_provider_contract.py`.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import ClassVar


@dataclass(frozen=True)
class Listing:
    """A ticker as traded in one currency."""

    symbol: str
    """Canonical, with no exchange suffix: `ENB`, `BRK.B`."""
    currency: str
    """`USD` or `CAD`."""
    provider_symbol: str
    """The provider's own ticker, such as `ENB.TO`. Stored for later calls, never shown."""
    name: str | None


@dataclass(frozen=True)
class ProviderQuote:
    price: Decimal
    previous_close: Decimal | None


class MarketProvider(ABC):
    """An empty result means the provider answered and had nothing. A failure to get an answer,
    such as an outage, raises: it must never look like an unknown ticker or a missing price."""

    key: ClassVar[str]
    """Stored with every provider symbol, so mappings from another provider never mix in."""
    name: ClassVar[str]
    """Shown in the UI."""
    example: ClassVar[str]
    """A ticker this provider knows. The contract tests look it up."""
    synthetic: ClassVar[bool] = False
    """True when the data is made up. The UI then says so."""

    @abstractmethod
    def lookup(self, symbol: str) -> list[Listing]:
        """Every listing of a ticker, at most one per (symbol, currency), each with its own
        provider symbol. Unknown gives `[]`.

        `symbol` arrives trimmed and uppercased.
        """

    @abstractmethod
    def quotes(self, provider_symbols: Sequence[str]) -> dict[str, ProviderQuote]:
        """Latest quotes by provider symbol. A symbol with no price is left out."""
