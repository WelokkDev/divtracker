"""The contract a market data provider implements.

The repo ships one provider, `demo`, with synthetic data. Real data comes from a provider you
write yourself and select with `MARKET_PROVIDER=module:Class`; it must pass
`tests/test_provider_contract.py`.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import ClassVar


class Capability(StrEnum):
    HISTORY = "history"
    DIVIDENDS = "dividends"
    SPLITS = "splits"
    PROFILE = "profile"
    FX = "fx"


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


@dataclass(frozen=True)
class ProviderBar:
    date: str
    """`YYYY-MM-DD`."""
    close: Decimal
    """The close on today's share basis: adjusted for every split up to the call, as
    `ProviderDividend.amount` is, and never for dividends. This is the price."""
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    adj_close: Decimal | None = None
    """Also adjusted for dividends. Stored for reference, never computed with."""
    volume: int | None = None


@dataclass(frozen=True)
class ProviderDividend:
    ex_date: str
    """`YYYY-MM-DD`."""
    amount: Decimal
    """Per share on today's basis: adjusted for every split up to the call, as today's price is."""
    currency: str
    """The currency the amount is paid in, which can differ from the listing's."""
    pay_date: str | None = None


@dataclass(frozen=True)
class ProviderSplit:
    """A 4-for-1 split is 1 old share to 4 new; a 1-for-10 reverse split is 10 to 1."""

    ex_date: str
    """`YYYY-MM-DD`, the first day the shares trade on the new basis."""
    old_shares: Decimal
    new_shares: Decimal


@dataclass(frozen=True)
class ProviderFxRate:
    date: str
    """`YYYY-MM-DD`."""
    close: Decimal
    """How many of the quote currency one unit of the base currency bought at the day's close."""


@dataclass(frozen=True)
class ProviderProfile:
    """A field the provider does not know is `None`."""

    exchange: str | None = None
    asset_type: str | None = None
    sector: str | None = None
    industry: str | None = None
    category: str | None = None
    fund_family: str | None = None
    expense_ratio: Decimal | None = None
    """A fraction: 0.0035 is 0.35%."""
    inception_date: str | None = None
    """`YYYY-MM-DD`."""
    website: str | None = None
    description: str | None = None


class MarketProvider(ABC):
    """An empty result means the provider answered and had nothing. A failure to get an answer,
    such as an outage, raises: it must never look like an unknown ticker or a missing price."""

    key: ClassVar[str]
    """Stored with every provider symbol, so mappings from another provider never mix in."""
    name: ClassVar[str]
    """Shown in the UI."""
    example: ClassVar[str]
    """A ticker this provider knows that pays dividends. The contract tests look it up."""
    synthetic: ClassVar[bool] = False
    """True when the data is made up. The UI then says so."""
    lacks: ClassVar[frozenset[Capability]] = frozenset()
    """What this provider cannot supply. Jobs skip it and the values stay `None`."""

    @abstractmethod
    def lookup(self, symbol: str) -> list[Listing]:
        """Every listing of a ticker, at most one per (symbol, currency), each with its own
        provider symbol. Unknown gives `[]`.

        `symbol` arrives trimmed and uppercased.
        """

    @abstractmethod
    def quotes(self, provider_symbols: Sequence[str]) -> dict[str, ProviderQuote]:
        """Latest quotes by provider symbol. A symbol with no price is left out."""

    def history(self, provider_symbol: str, start: str, end: str) -> list[ProviderBar]:
        """Daily bars from `start` to `end` inclusive, oldest first, at most one per date.

        Dates are `YYYY-MM-DD`. An unknown symbol gives `[]`. Required unless `lacks` declares
        `Capability.HISTORY`.
        """
        raise NotImplementedError

    def dividends(self, provider_symbol: str, start: str, end: str) -> list[ProviderDividend]:
        """Dividends with ex-dates from `start` to `end` inclusive, oldest first, at most one per
        ex-date.

        Dates are `YYYY-MM-DD`. An unknown symbol gives `[]`. Required unless `lacks` declares
        `Capability.DIVIDENDS`.
        """
        raise NotImplementedError

    def splits(self, provider_symbol: str, start: str, end: str) -> list[ProviderSplit]:
        """Splits with ex-dates from `start` to `end` inclusive, oldest first, at most one per
        ex-date.

        Dates are `YYYY-MM-DD`. An unknown symbol gives `[]`. Required unless `lacks` declares
        `Capability.SPLITS`.
        """
        raise NotImplementedError

    def profile(self, provider_symbol: str) -> ProviderProfile | None:
        """What the instrument is, or `None` for an unknown symbol. Required unless `lacks`
        declares `Capability.PROFILE`."""
        raise NotImplementedError

    def fx_rates(self, base: str, quote: str, start: str, end: str) -> list[ProviderFxRate]:
        """Daily closes of `base` in `quote` from `start` to `end` inclusive, oldest first, at
        most one per date. `USD`, `CAD` gives how many CAD one USD bought.

        Dates are `YYYY-MM-DD`. A pair the provider does not know gives `[]`. Required unless
        `lacks` declares `Capability.FX`.
        """
        raise NotImplementedError
