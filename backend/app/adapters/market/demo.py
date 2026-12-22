"""Synthetic market data for six fictional companies. Never touches the network."""

import hashlib
import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.adapters.market.base import (
    Listing,
    MarketProvider,
    ProviderBar,
    ProviderDividend,
    ProviderFxRate,
    ProviderProfile,
    ProviderQuote,
    ProviderSplit,
)
from app.instruments.identity import make_symbol_id

CENT = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")

COMPANIES = {
    "MAPL": ("Maple Pipelines", ("USD", "CAD")),
    "BRCH": ("Birch Bank", ("CAD",)),
    "CDAR.B": ("Cedar Telecom Class B", ("CAD",)),
    "OAKU": ("Oak Utilities", ("USD",)),
    "ELMW": ("Elmwood Insurance", ("USD",)),
    "SPRC": ("Spruce Energy Income Fund", ("CAD",)),
}

# Payments a year. Elmwood Insurance pays none.
PAYOUTS = {"MAPL": 4, "BRCH": 4, "CDAR.B": 4, "OAKU": 4, "SPRC": 12}

# `(ex_date, old_shares, new_shares)`
SPLITS = {"MAPL": [("2025-06-16", 1, 2)]}

_STOCK = "Common Stock"

PROFILES = {
    "MAPL": ProviderProfile(
        asset_type=_STOCK,
        sector="Energy",
        industry="Oil & Gas Midstream",
        description="A made-up pipeline operator that moves crude oil and natural gas.",
    ),
    "BRCH": ProviderProfile(
        asset_type=_STOCK,
        sector="Financial Services",
        industry="Banks",
        description="A made-up retail and commercial bank.",
    ),
    "CDAR.B": ProviderProfile(
        asset_type=_STOCK,
        sector="Communication Services",
        industry="Telecom Services",
        description="The non-voting shares of a made-up wireless and cable company.",
    ),
    "OAKU": ProviderProfile(
        asset_type=_STOCK,
        sector="Utilities",
        industry="Regulated Electric",
        description="A made-up electric utility with regulated rates.",
    ),
    "ELMW": ProviderProfile(
        asset_type=_STOCK,
        sector="Financial Services",
        industry="Insurance",
        description="A made-up insurer that keeps its earnings and pays no dividend.",
    ),
    "SPRC": ProviderProfile(
        asset_type="ETF",
        category="Energy Equity",
        fund_family="Spruce Funds",
        expense_ratio=Decimal("0.0055"),
        inception_date="2012-05-14",
        description="A made-up fund that holds energy producers and pays monthly.",
    ),
}

EXCHANGES = {"USD": "NYSE", "CAD": "TSX"}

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


def _base(symbol_id: str) -> float:
    return 10 + 100 * float(_fraction(symbol_id))


def _close(symbol_id: str, day: date) -> Decimal:
    """A made-up close that depends only on the instrument and the day."""
    base = _base(symbol_id)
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


def _ex_dates(symbol_id: str, per_year: int, first: date, last: date) -> list[date]:
    step = 12 // per_year
    months = range(1 + int(_fraction(f"{symbol_id} month") * step), 13, step)
    days = (
        _last_weekday(date(year, month, 15))
        for year in range(first.year, last.year + 1)
        for month in months
    )
    return [day for day in days if first <= day <= last]


def _dividend(symbol_id: str, currency: str, per_year: int, ex_date: date) -> ProviderDividend:
    """A yield of 3 to 6% of the base price, raised each January. Monthly payers vary."""
    yearly = _base(symbol_id) * (0.03 + 0.03 * float(_fraction(f"{symbol_id} yield")))
    growth = 1.01 + 0.05 * float(_fraction(f"{symbol_id} growth"))
    amount = yearly / per_year * growth ** (ex_date.year - 2026)
    if per_year == 12:
        amount *= 0.95 + 0.1 * float(_fraction(f"{symbol_id} {ex_date}"))
    return ProviderDividend(
        ex_date=ex_date.isoformat(),
        amount=Decimal(amount).quantize(FOUR_PLACES),
        currency=currency,
        pay_date=_last_weekday(ex_date + timedelta(days=16)).isoformat(),
    )


def _usd_cad(day: date) -> Decimal:
    n = day.toordinal()
    drift = 0.05 * math.sin(n / 400) + 0.02 * math.sin(n / 60)
    noise = (float(_fraction(f"USD_CAD {day}")) - 0.5) * 0.004
    return Decimal(1.35 + drift + noise).quantize(FOUR_PLACES)


def _weekdays(start: str, end: str) -> list[date]:
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    days = (first + timedelta(days=n) for n in range((last - first).days + 1))
    return [day for day in days if day.weekday() < 5]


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
        return [_bar(symbol_id, day) for day in _weekdays(start, end)]

    def dividends(self, provider_symbol: str, start: str, end: str) -> list[ProviderDividend]:
        listing = LISTINGS.get(provider_symbol)
        per_year = PAYOUTS.get(listing.symbol) if listing else None
        if listing is None or per_year is None:
            return []
        symbol_id = make_symbol_id(listing.symbol, listing.currency)
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        return [
            _dividend(symbol_id, listing.currency, per_year, day)
            for day in _ex_dates(symbol_id, per_year, first, last)
        ]

    def splits(self, provider_symbol: str, start: str, end: str) -> list[ProviderSplit]:
        listing = LISTINGS.get(provider_symbol)
        if listing is None:
            return []
        return [
            ProviderSplit(ex_date, Decimal(old), Decimal(new))
            for ex_date, old, new in SPLITS.get(listing.symbol, [])
            if start <= ex_date <= end
        ]

    def profile(self, provider_symbol: str) -> ProviderProfile | None:
        listing = LISTINGS.get(provider_symbol)
        if listing is None:
            return None
        return replace(PROFILES[listing.symbol], exchange=EXCHANGES[listing.currency])

    def fx_rates(self, base: str, quote: str, start: str, end: str) -> list[ProviderFxRate]:
        if (base, quote) != ("USD", "CAD"):
            return []
        return [ProviderFxRate(day.isoformat(), _usd_cad(day)) for day in _weekdays(start, end)]
