"""Income in the currency it was paid in. Nothing is converted, nothing is summed across
currencies, and a value that cannot be established is `None`, never 0."""

from collections.abc import Iterable
from dataclasses import dataclass, fields
from decimal import Decimal
from enum import StrEnum

from app.accounting.dates import plain_date

_ZERO = Decimal(0)


class IncomeType(StrEnum):
    DIVIDEND = "DIVIDEND"
    DISTRIBUTION = "DISTRIBUTION"
    RETURN_OF_CAPITAL = "RETURN_OF_CAPITAL"
    STOCK_DIVIDEND = "STOCK_DIVIDEND"
    PAYMENT_IN_LIEU = "PAYMENT_IN_LIEU"
    INTEREST = "INTEREST"
    OTHER_INCOME = "OTHER_INCOME"


CASH_TYPES = frozenset({IncomeType.DIVIDEND, IncomeType.DISTRIBUTION, IncomeType.PAYMENT_IN_LIEU})
NEUTRAL_TYPES = frozenset({IncomeType.INTEREST, IncomeType.OTHER_INCOME})
"""The types that may name no security."""


class Category(StrEnum):
    CASH_DISTRIBUTION = "cash_distribution"
    RETURN_OF_CAPITAL = "return_of_capital"
    STOCK_DIVIDEND = "stock_dividend"
    INTEREST = "interest"
    OTHER_INCOME = "other_income"


@dataclass(frozen=True)
class IncomeFacts:
    """Each field is unknown until it is given."""

    currency: str | None = None
    gross_amount: Decimal | None = None
    net_amount: Decimal | None = None
    amount: Decimal | None = None
    withholding_tax_amount: Decimal | None = None
    withholding_tax_currency: str | None = None
    per_share_rate: Decimal | None = None
    ex_date: str | None = None
    pay_date: str | None = None
    quantity: Decimal | None = None
    reported_value_amount: Decimal | None = None
    reported_value_currency: str | None = None
    cash_in_lieu_amount: Decimal | None = None
    cash_in_lieu_currency: str | None = None
    fx_rate_to_cad: Decimal | None = None


_PAIRS = (
    ("withholding_tax_amount", "withholding_tax_currency"),
    ("reported_value_amount", "reported_value_currency"),
    ("cash_in_lieu_amount", "cash_in_lieu_currency"),
)
_DECIMALS = (
    "gross_amount",
    "net_amount",
    "amount",
    "withholding_tax_amount",
    "per_share_rate",
    "quantity",
    "reported_value_amount",
    "cash_in_lieu_amount",
    "fx_rate_to_cad",
)
_WITHHOLDING = frozenset({"withholding_tax_amount", "withholding_tax_currency"})
_PAYMENT = frozenset({"per_share_rate", "ex_date", "pay_date", "fx_rate_to_cad"})
_SHAPES: dict[IncomeType, tuple[frozenset[str], frozenset[str]]] = {
    **dict.fromkeys(
        CASH_TYPES,
        (frozenset({"currency"}), _PAYMENT | _WITHHOLDING | {"gross_amount", "net_amount"}),
    ),
    IncomeType.RETURN_OF_CAPITAL: (frozenset({"currency", "amount"}), _PAYMENT),
    IncomeType.STOCK_DIVIDEND: (
        frozenset({"quantity"}),
        frozenset({field for pair in _PAIRS[1:] for field in pair}),
    ),
    **dict.fromkeys(
        NEUTRAL_TYPES,
        (frozenset({"currency", "amount"}), _WITHHOLDING | {"fx_rate_to_cad"}),
    ),
}
"""The facts each type requires, and the further facts it may carry."""

_LABELS = {
    "currency": "currency",
    "gross_amount": "gross amount",
    "net_amount": "net amount",
    "amount": "amount",
    "withholding_tax_amount": "withholding tax",
    "withholding_tax_currency": "withholding tax",
    "per_share_rate": "per-share rate",
    "ex_date": "ex-date",
    "pay_date": "pay date",
    "quantity": "quantity",
    "reported_value_amount": "reported value",
    "reported_value_currency": "reported value",
    "cash_in_lieu_amount": "cash in lieu",
    "cash_in_lieu_currency": "cash in lieu",
    "fx_rate_to_cad": "FX rate",
}


def check_income(event_type: IncomeType, has_security: bool, facts: IncomeFacts) -> None:
    """Raises `ValueError` when the facts cannot describe an `event_type`. The message names the
    fact and the rule, never a value."""
    if not isinstance(event_type, IncomeType):
        raise ValueError("An income type is one of the seven.")
    if not has_security and event_type not in NEUTRAL_TYPES:
        raise ValueError("A security is required for this income type.")
    for name in _DECIMALS:
        value = getattr(facts, name)
        if value is None:
            continue
        if not isinstance(value, Decimal):
            raise TypeError(f"The {_LABELS[name]} must be an exact decimal.")
        if not value.is_finite() or value < 0:
            raise ValueError(f"The {_LABELS[name]} must be a finite amount of 0 or more.")
    for name in ("ex_date", "pay_date"):
        value = getattr(facts, name)
        if value is not None:
            plain_date(value, name)
    required, optional = _SHAPES[event_type]
    for item in fields(IncomeFacts):
        present = getattr(facts, item.name) is not None
        if item.name in required and not present:
            raise ValueError(f"The {_LABELS[item.name]} is required for this income type.")
        if present and item.name not in required | optional:
            raise ValueError(f"The {_LABELS[item.name]} does not apply to this income type.")
    if event_type in CASH_TYPES and facts.gross_amount is None and facts.net_amount is None:
        raise ValueError("A gross or a net amount is required for this income type.")
    if facts.quantity is not None and facts.quantity <= 0:
        raise ValueError("The quantity must be more than 0.")
    if facts.fx_rate_to_cad is not None and facts.fx_rate_to_cad <= 0:
        raise ValueError("The FX rate must be more than 0.")
    for amount, currency in _PAIRS:
        if (getattr(facts, amount) is None) != (getattr(facts, currency) is None):
            raise ValueError(f"The {_LABELS[amount]} needs both an amount and a currency.")


@dataclass(frozen=True)
class Amount:
    value: Decimal
    currency: str
    derived: bool = False
    """Worked out here rather than reported."""


@dataclass(frozen=True)
class _Result:
    activity_id: str
    event_type: IncomeType
    symbol_id: str | None


@dataclass(frozen=True)
class CashDistribution(_Result):
    """`consistent` is false when the reported gross, net, and withholding disagree, or the
    withholding exceeds the gross. The reported facts stand and nothing is derived."""

    currency: str
    gross: Amount | None
    net: Amount | None
    withholding: Amount | None
    consistent: bool


@dataclass(frozen=True)
class ReturnOfCapital(_Result):
    amount: Amount


@dataclass(frozen=True)
class StockDividend(_Result):
    quantity: Decimal
    reported_value: Amount | None
    cash_in_lieu: Amount | None


@dataclass(frozen=True)
class NeutralAmount(_Result):
    """Interest or other income: an amount that is neither gross nor net."""

    amount: Amount
    withholding: Amount | None


IncomeResult = CashDistribution | ReturnOfCapital | StockDividend | NeutralAmount


def _required[T](value: T | None) -> T:
    if value is None:
        raise ValueError("A fact this income type requires is missing.")
    return value


def _reported(value: Decimal | None, currency: str | None) -> Amount | None:
    return None if value is None or currency is None else Amount(value, currency)


def income_result(
    activity_id: str, event_type: IncomeType, symbol_id: str | None, facts: IncomeFacts
) -> IncomeResult:
    check_income(event_type, symbol_id is not None, facts)
    base = (activity_id, event_type, symbol_id)
    if event_type in CASH_TYPES:
        return _cash_distribution(base, _required(facts.currency), facts)
    if event_type == IncomeType.STOCK_DIVIDEND:
        return StockDividend(
            *base,
            quantity=_required(facts.quantity),
            reported_value=_reported(facts.reported_value_amount, facts.reported_value_currency),
            cash_in_lieu=_reported(facts.cash_in_lieu_amount, facts.cash_in_lieu_currency),
        )
    amount = Amount(_required(facts.amount), _required(facts.currency))
    if event_type == IncomeType.RETURN_OF_CAPITAL:
        return ReturnOfCapital(*base, amount=amount)
    withholding = _reported(facts.withholding_tax_amount, facts.withholding_tax_currency)
    return NeutralAmount(*base, amount=amount, withholding=withholding)


def _cash_distribution(
    base: tuple[str, IncomeType, str | None], currency: str, facts: IncomeFacts
) -> CashDistribution:
    """Net is gross less withholding, or gross is net plus withholding, only with a known
    withholding in the distribution's own currency. Gross and net together never imply one."""
    gross = _reported(facts.gross_amount, currency)
    net = _reported(facts.net_amount, currency)
    withholding = _reported(facts.withholding_tax_amount, facts.withholding_tax_currency)
    usable = withholding if withholding is not None and withholding.currency == currency else None
    consistent = usable is None or (
        (gross is None or usable.value <= gross.value)
        and (gross is None or net is None or gross.value - usable.value == net.value)
    )
    if consistent and usable is not None:
        if gross is not None and net is None:
            net = Amount(gross.value - usable.value, currency, derived=True)
        elif net is not None and gross is None:
            gross = Amount(net.value + usable.value, currency, derived=True)
    return CashDistribution(*base, currency, gross, net, withholding, consistent)


@dataclass(frozen=True)
class Subtotal:
    """One (category, metric, scope). The scope is a currency, or the security for a stock
    dividend's quantity.

    `total` is the sum only when it is complete: nothing in this bucket is unknown
    (`unknown_count`), and no unknown of the metric lacks a currency that might have put it here
    (`unscoped_unknown_count`). Otherwise it is `None`, and `known_sum` sums what is known."""

    category: Category
    metric: str
    scope: str
    event_count: int
    known_count: int
    unknown_count: int
    unscoped_unknown_count: int
    derived_count: int
    known_sum: Decimal
    total: Decimal | None

    @property
    def complete(self) -> bool:
        return self.total is not None


@dataclass(frozen=True)
class MetricCoverage:
    """Every activity that could carry one (category, metric), including metrics no activity
    gave, so a fact that is always missing still shows as incomplete."""

    category: Category
    metric: str
    event_count: int
    known_count: int
    unknown_count: int
    unscoped_unknown_count: int
    scopes: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return self.unknown_count == 0 and self.unscoped_unknown_count == 0


@dataclass(frozen=True)
class IncomeAggregate:
    """Nothing is summed across currencies, securities, or categories."""

    subtotals: dict[tuple[Category, str, str], Subtotal]
    coverage: dict[tuple[Category, str], MetricCoverage]
    event_count: int
    inconsistent_count: int


class _Bucket:
    def __init__(self) -> None:
        self.events = self.known = self.unknown = self.derived = 0
        self.total = _ZERO


class _Metric:
    def __init__(self) -> None:
        self.events = self.unscoped = 0
        self.buckets: dict[str, _Bucket] = {}

    def known(self, scope: str, value: Decimal, derived: bool = False) -> None:
        bucket = self._count(scope)
        bucket.known += 1
        bucket.total += value
        bucket.derived += derived

    def unknown_in(self, scope: str) -> None:
        """A missing value whose currency is known: a distribution's gross or net."""
        self._count(scope).unknown += 1

    def unknown_unscoped(self) -> None:
        """A missing value with no currency of its own, which could belong to any bucket."""
        self.events += 1
        self.unscoped += 1

    def _count(self, scope: str) -> _Bucket:
        self.events += 1
        bucket = self.buckets.setdefault(scope, _Bucket())
        bucket.events += 1
        return bucket


def aggregate_income(results: Iterable[IncomeResult]) -> IncomeAggregate:
    """Sums per (category, metric, scope). The result does not depend on the order of `results`;
    an activity that appears twice is refused rather than counted twice."""
    seen: set[str] = set()
    metrics: dict[tuple[Category, str], _Metric] = {}
    inconsistent = 0

    def metric(category: Category, name: str) -> _Metric:
        return metrics.setdefault((category, name), _Metric())

    def optional(category: Category, name: str, amount: Amount | None) -> None:
        if amount is None:
            metric(category, name).unknown_unscoped()
        else:
            metric(category, name).known(amount.currency, amount.value, amount.derived)

    for result in results:
        if result.activity_id in seen:
            raise ValueError("An activity can be counted only once.")
        seen.add(result.activity_id)
        match result:
            case CashDistribution():
                inconsistent += not result.consistent
                for name, amount in (("gross", result.gross), ("net", result.net)):
                    if amount is None:
                        metric(Category.CASH_DISTRIBUTION, name).unknown_in(result.currency)
                    else:
                        metric(Category.CASH_DISTRIBUTION, name).known(
                            result.currency, amount.value, amount.derived
                        )
                optional(Category.CASH_DISTRIBUTION, "withholding", result.withholding)
            case ReturnOfCapital():
                metric(Category.RETURN_OF_CAPITAL, "amount").known(
                    result.amount.currency, result.amount.value
                )
            case StockDividend():
                metric(Category.STOCK_DIVIDEND, "quantity").known(
                    _required(result.symbol_id), result.quantity
                )
                optional(Category.STOCK_DIVIDEND, "reported_value", result.reported_value)
                optional(Category.STOCK_DIVIDEND, "cash_in_lieu", result.cash_in_lieu)
            case NeutralAmount():
                category = Category(result.event_type.lower())
                metric(category, "amount").known(result.amount.currency, result.amount.value)
                optional(category, "withholding", result.withholding)

    subtotals: dict[tuple[Category, str, str], Subtotal] = {}
    coverage: dict[tuple[Category, str], MetricCoverage] = {}
    for (category, name), found in sorted(metrics.items()):
        for scope, bucket in sorted(found.buckets.items()):
            complete = bucket.unknown == 0 and found.unscoped == 0
            subtotals[category, name, scope] = Subtotal(
                category=category,
                metric=name,
                scope=scope,
                event_count=bucket.events,
                known_count=bucket.known,
                unknown_count=bucket.unknown,
                unscoped_unknown_count=found.unscoped,
                derived_count=bucket.derived,
                known_sum=bucket.total,
                total=bucket.total if complete else None,
            )
        coverage[category, name] = MetricCoverage(
            category=category,
            metric=name,
            event_count=found.events,
            known_count=sum(bucket.known for bucket in found.buckets.values()),
            unknown_count=sum(bucket.unknown for bucket in found.buckets.values()),
            unscoped_unknown_count=found.unscoped,
            scopes=tuple(sorted(found.buckets)),
        )
    return IncomeAggregate(subtotals, coverage, len(seen), inconsistent)
