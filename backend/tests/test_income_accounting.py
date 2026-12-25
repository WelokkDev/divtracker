import itertools
import random
from decimal import Decimal
from typing import Any

import pytest

from app.accounting.income import (
    Amount,
    CashDistribution,
    Category,
    IncomeAggregate,
    IncomeFacts,
    IncomeResult,
    IncomeType,
    NeutralAmount,
    ReturnOfCapital,
    StockDividend,
    Subtotal,
    aggregate_income,
    check_income,
    income_result,
)

D = Decimal
SYMBOL = "SYNT_USD"
CASH = Category.CASH_DISTRIBUTION
MINIMAL: dict[str, dict[str, object]] = {
    "DIVIDEND": {"currency": "USD", "gross_amount": D("12.50")},
    "DISTRIBUTION": {"currency": "USD", "net_amount": D("3.1")},
    "PAYMENT_IN_LIEU": {"currency": "USD", "gross_amount": D(1)},
    "RETURN_OF_CAPITAL": {"currency": "USD", "amount": D("4.25")},
    "STOCK_DIVIDEND": {"quantity": D("0.5")},
    "INTEREST": {"currency": "CAD", "amount": D("0.73")},
    "OTHER_INCOME": {"currency": "USD", "amount": D(2)},
}
_ids = itertools.count(1)


def facts(event_type: str, **values: object) -> IncomeFacts:
    return IncomeFacts(**{**MINIMAL[event_type], **values})  # type: ignore[arg-type]  # test data


def result(event_type: str, symbol_id: str | None = "", **values: object) -> IncomeResult:
    if symbol_id == "":
        symbol_id = None if event_type in ("INTEREST", "OTHER_INCOME") else SYMBOL
    kind = IncomeType(event_type)
    return income_result(str(next(_ids)), kind, symbol_id, facts(event_type, **values))


def dividend(**values: Any) -> CashDistribution:
    found = result("DIVIDEND", **values)
    assert isinstance(found, CashDistribution)
    return found


def stock(**values: Any) -> IncomeResult:
    return result("STOCK_DIVIDEND", **values)


def amount(found: Amount | None) -> tuple[Decimal, str, bool] | None:
    return None if found is None else (found.value, found.currency, found.derived)


def sub(aggregate: IncomeAggregate, category: Category, metric: str, scope: str) -> Subtotal:
    return aggregate.subtotals[category, metric, scope]


def test_a_gross_alone_establishes_nothing_else() -> None:
    found = dividend(gross_amount=D(100))

    assert amount(found.gross) == (D(100), "USD", False)
    assert found.net is None and found.withholding is None and found.consistent


def test_a_net_alone_establishes_nothing_else() -> None:
    found = dividend(gross_amount=None, net_amount=D(85))

    assert amount(found.net) == (D(85), "USD", False)
    assert found.gross is None and found.withholding is None and found.consistent


def test_gross_and_net_together_imply_no_withholding() -> None:
    found = dividend(gross_amount=D(100), net_amount=D(85))

    assert amount(found.gross) == (D(100), "USD", False)
    assert amount(found.net) == (D(85), "USD", False)
    assert found.withholding is None and found.consistent


def test_a_zero_withholding_is_known_and_a_missing_one_is_unknown() -> None:
    known = dividend(
        gross_amount=D(100), withholding_tax_amount=D(0), withholding_tax_currency="USD"
    )
    assert amount(known.withholding) == (D(0), "USD", False)
    assert amount(known.net) == (D(100), "USD", True)

    unknown = dividend(gross_amount=D(100))
    assert unknown.withholding is None and unknown.net is None


def test_a_withholding_in_the_same_currency_derives_the_net_exactly() -> None:
    found = dividend(
        gross_amount=D("100.10"), withholding_tax_amount=D("15.015"), withholding_tax_currency="USD"
    )

    assert amount(found.net) == (D("85.085"), "USD", True)
    assert amount(found.gross) == (D("100.10"), "USD", False)


def test_a_withholding_in_the_same_currency_derives_the_gross_exactly() -> None:
    found = dividend(
        gross_amount=None,
        net_amount=D("0.1"),
        withholding_tax_amount=D("0.2"),
        withholding_tax_currency="USD",
    )

    assert amount(found.gross) == (D("0.3"), "USD", True)
    assert amount(found.net) == (D("0.1"), "USD", False)


def test_a_withholding_in_another_currency_derives_nothing() -> None:
    found = dividend(
        gross_amount=D(100), withholding_tax_amount=D(15), withholding_tax_currency="CAD"
    )
    assert amount(found.withholding) == (D(15), "CAD", False)
    assert found.net is None and found.consistent

    found = dividend(
        gross_amount=None,
        net_amount=D(85),
        withholding_tax_amount=D(15),
        withholding_tax_currency="CAD",
    )
    assert found.gross is None


def test_amounts_that_disagree_keep_every_reported_fact_and_derive_nothing() -> None:
    found = dividend(
        gross_amount=D(100),
        net_amount=D(80),
        withholding_tax_amount=D(15),
        withholding_tax_currency="USD",
    )

    assert found.consistent is False
    assert (amount(found.gross), amount(found.net), amount(found.withholding)) == (
        (D(100), "USD", False),
        (D(80), "USD", False),
        (D(15), "USD", False),
    )


def test_a_withholding_above_the_gross_derives_no_net() -> None:
    found = dividend(
        gross_amount=D(10), withholding_tax_amount=D(15), withholding_tax_currency="USD"
    )

    assert found.consistent is False and found.net is None
    assert amount(found.gross) == (D(10), "USD", False)


def test_a_derived_value_leaves_the_reported_facts_alone() -> None:
    reported = facts(
        "DIVIDEND",
        gross_amount=D(100),
        withholding_tax_amount=D(15),
        withholding_tax_currency="USD",
    )

    found = income_result("1", IncomeType.DIVIDEND, SYMBOL, reported)

    assert isinstance(found, CashDistribution)
    assert found.net is not None and found.net.derived
    assert found.gross is not None and not found.gross.derived
    assert reported.net_amount is None


def test_a_missing_value_is_never_zero() -> None:
    found = [dividend(gross_amount=D(1)), result("INTEREST"), result("STOCK_DIVIDEND")]
    for item in found:
        for name in ("net", "withholding", "reported_value", "cash_in_lieu"):
            assert getattr(item, name, None) is None


@pytest.mark.parametrize(
    ("event_type", "kind"),
    [
        ("DIVIDEND", CashDistribution),
        ("DISTRIBUTION", CashDistribution),
        ("PAYMENT_IN_LIEU", CashDistribution),
        ("RETURN_OF_CAPITAL", ReturnOfCapital),
        ("STOCK_DIVIDEND", StockDividend),
        ("INTEREST", NeutralAmount),
        ("OTHER_INCOME", NeutralAmount),
    ],
)
def test_each_type_has_its_own_result(event_type: str, kind: type) -> None:
    found = result(event_type)

    assert type(found) is kind
    assert found.event_type == event_type


def test_a_return_of_capital_is_not_a_dividend() -> None:
    found = result("RETURN_OF_CAPITAL", amount=D(40), per_share_rate=D("0.4"), ex_date="2026-05-20")

    assert isinstance(found, ReturnOfCapital)
    assert amount(found.amount) == (D(40), "USD", False)
    assert not hasattr(found, "gross") and not hasattr(found, "net")


def test_a_stock_dividend_is_shares_and_its_value_is_not_a_payment() -> None:
    found = stock(
        quantity=D("2.5"),
        reported_value_amount=D("37.50"),
        reported_value_currency="USD",
        cash_in_lieu_amount=D("4.75"),
        cash_in_lieu_currency="CAD",
    )

    assert isinstance(found, StockDividend)
    assert found.quantity == D("2.5")
    assert amount(found.reported_value) == (D("37.50"), "USD", False)
    assert amount(found.cash_in_lieu) == (D("4.75"), "CAD", False)
    assert not hasattr(found, "gross") and not hasattr(found, "amount")
    bare = stock()
    assert isinstance(bare, StockDividend)
    assert bare.reported_value is None and bare.cash_in_lieu is None


@pytest.mark.parametrize("event_type", ["INTEREST", "OTHER_INCOME"])
def test_interest_is_an_amount_and_never_gross_or_net(event_type: str) -> None:
    found = result(
        event_type,
        currency="CAD",
        amount=D("9.99"),
        withholding_tax_amount=D(1),
        withholding_tax_currency="CAD",
    )

    assert isinstance(found, NeutralAmount)
    assert amount(found.amount) == (D("9.99"), "CAD", False)
    assert amount(found.withholding) == (D(1), "CAD", False)
    assert not hasattr(found, "gross")
    with_security = result(event_type, symbol_id=SYMBOL)
    assert with_security.symbol_id == SYMBOL


@pytest.mark.parametrize("event_type", ["BUY", "SELL", "TRANSFER_IN", "FEE", ""])
def test_a_type_outside_the_seven_is_refused(event_type: str) -> None:
    with pytest.raises(ValueError, match="income type"):
        check_income(event_type, True, facts("DIVIDEND"))  # type: ignore[arg-type]  # the refusal under test


@pytest.mark.parametrize(
    ("event_type", "has_security", "values", "rule"),
    [
        ("DIVIDEND", True, {"gross_amount": D("NaN")}, "finite"),
        ("DIVIDEND", True, {"gross_amount": D(-1)}, "0 or more"),
        ("DIVIDEND", True, {"withholding_tax_amount": D(1)}, "withholding tax"),
        ("DIVIDEND", True, {"ex_date": "2026-5-1"}, "ex_date"),
        ("DIVIDEND", True, {"ex_date": "2026-05-01T09:00"}, "ex_date"),
        ("DIVIDEND", False, {}, "security"),
        ("DIVIDEND", True, {"gross_amount": None}, "gross or a net"),
        ("DIVIDEND", True, {"currency": None}, "currency"),
        ("DIVIDEND", True, {"amount": D(1)}, "amount"),
        ("DIVIDEND", True, {"quantity": D(1)}, "quantity"),
        ("RETURN_OF_CAPITAL", True, {"amount": None}, "amount"),
        (
            "RETURN_OF_CAPITAL",
            True,
            {"withholding_tax_amount": D(1), "withholding_tax_currency": "USD"},
            "withholding",
        ),
        ("STOCK_DIVIDEND", False, {}, "security"),
        ("STOCK_DIVIDEND", True, {"quantity": None}, "quantity"),
        ("STOCK_DIVIDEND", True, {"quantity": D(0)}, "quantity"),
        ("STOCK_DIVIDEND", True, {"currency": "USD"}, "currency"),
        ("STOCK_DIVIDEND", True, {"fx_rate_to_cad": D("1.3")}, "FX rate"),
        ("STOCK_DIVIDEND", True, {"reported_value_amount": D(30)}, "reported value"),
        ("INTEREST", True, {"amount": None}, "amount"),
        ("INTEREST", True, {"ex_date": "2026-05-01"}, "ex-date"),
        ("INTEREST", True, {"fx_rate_to_cad": D(0)}, "FX rate"),
    ],
)
def test_impossible_facts_are_refused_without_their_values(
    event_type: str, has_security: bool, values: dict[str, object], rule: str
) -> None:
    with pytest.raises(ValueError, match=rule) as refusal:
        check_income(IncomeType(event_type), has_security, facts(event_type, **values))

    for secret in ("12.50", "12.5", "2026"):
        assert secret not in str(refusal.value)


def test_a_float_is_refused() -> None:
    with pytest.raises(TypeError, match="exact decimal"):
        check_income(IncomeType.DIVIDEND, True, facts("DIVIDEND", gross_amount=12.5))


def test_a_security_is_optional_only_for_interest_and_other_income() -> None:
    check_income(IncomeType.INTEREST, False, facts("INTEREST"))
    check_income(IncomeType.OTHER_INCOME, False, facts("OTHER_INCOME"))
    for event_type in ("DIVIDEND", "DISTRIBUTION", "PAYMENT_IN_LIEU", "RETURN_OF_CAPITAL"):
        with pytest.raises(ValueError, match="security"):
            check_income(IncomeType(event_type), False, facts(event_type))


def test_usd_and_cad_never_combine() -> None:
    aggregate = aggregate_income(
        [
            dividend(
                gross_amount=D(100), withholding_tax_amount=D(15), withholding_tax_currency="USD"
            ),
            dividend(
                currency="CAD",
                gross_amount=D(50),
                withholding_tax_amount=D(5),
                withholding_tax_currency="CAD",
            ),
        ]
    )

    assert sub(aggregate, CASH, "gross", "USD").total == D(100)
    assert sub(aggregate, CASH, "gross", "CAD").total == D(50)
    assert sub(aggregate, CASH, "net", "USD").total == D(85)
    assert sub(aggregate, CASH, "net", "CAD").total == D(45)
    assert {scope for _, _, scope in aggregate.subtotals} == {"USD", "CAD"}


def test_each_family_is_summed_apart_and_nothing_is_a_grand_total() -> None:
    aggregate = aggregate_income(
        [
            dividend(
                gross_amount=D(100), withholding_tax_amount=D(15), withholding_tax_currency="USD"
            ),
            result("DISTRIBUTION", gross_amount=None, net_amount=D(20)),
            result("PAYMENT_IN_LIEU", gross_amount=D(5)),
            result("RETURN_OF_CAPITAL", amount=D(40)),
            stock(
                quantity=D(2),
                reported_value_amount=D(30),
                reported_value_currency="USD",
                cash_in_lieu_amount=D(1),
                cash_in_lieu_currency="USD",
            ),
            result("INTEREST", currency="USD", amount=D(7)),
            result("OTHER_INCOME", amount=D(3)),
        ]
    )

    assert (aggregate.event_count, aggregate.inconsistent_count) == (7, 0)
    gross = sub(aggregate, CASH, "gross", "USD")
    assert (gross.known_sum, gross.total, gross.unknown_count) == (D(105), None, 1)
    assert sub(aggregate, Category.RETURN_OF_CAPITAL, "amount", "USD").total == D(40)
    assert sub(aggregate, Category.STOCK_DIVIDEND, "quantity", SYMBOL).total == D(2)
    assert sub(aggregate, Category.STOCK_DIVIDEND, "reported_value", "USD").total == D(30)
    assert sub(aggregate, Category.STOCK_DIVIDEND, "cash_in_lieu", "USD").total == D(1)
    assert sub(aggregate, Category.INTEREST, "amount", "USD").total == D(7)
    assert sub(aggregate, Category.OTHER_INCOME, "amount", "USD").total == D(3)
    assert not hasattr(aggregate, "total")


def test_an_activity_counts_once_and_a_repeat_is_refused() -> None:
    once = dividend(gross_amount=D(100))

    assert sub(aggregate_income([once]), CASH, "gross", "USD").total == D(100)
    with pytest.raises(ValueError, match="only once"):
        aggregate_income([once, once])


def test_two_separate_identical_payments_both_count() -> None:
    total = sub(
        aggregate_income([dividend(gross_amount=D(100)), dividend(gross_amount=D(100))]),
        CASH,
        "gross",
        "USD",
    )

    assert (total.total, total.event_count, total.known_count) == (D(200), 2, 2)


def test_an_incomplete_total_never_passes_for_a_complete_one() -> None:
    aggregate = aggregate_income(
        [
            dividend(
                gross_amount=D(100), withholding_tax_amount=D(15), withholding_tax_currency="USD"
            ),
            dividend(gross_amount=D(50)),
        ]
    )

    net = sub(aggregate, CASH, "net", "USD")
    assert (net.total, net.known_sum, net.known_count, net.unknown_count, net.derived_count) == (
        None,
        D(85),
        1,
        1,
        1,
    )
    assert not net.complete
    withholding = sub(aggregate, CASH, "withholding", "USD")
    assert (
        withholding.total,
        withholding.known_sum,
        withholding.unknown_count,
        withholding.unscoped_unknown_count,
    ) == (None, D(15), 0, 1)
    gross = sub(aggregate, CASH, "gross", "USD")
    assert (gross.total, gross.complete, gross.derived_count) == (D(150), True, 0)

    disagreeing = aggregate_income(
        [
            dividend(
                gross_amount=D(10),
                net_amount=D(1),
                withholding_tax_amount=D(15),
                withholding_tax_currency="USD",
            )
        ]
    )
    assert disagreeing.inconsistent_count == 1
    net = sub(disagreeing, CASH, "net", "USD")
    assert (net.total, net.derived_count) == (D(1), 0)


def test_a_withholding_in_another_currency_is_summed_in_its_own() -> None:
    aggregate = aggregate_income(
        [
            dividend(
                gross_amount=D(100), withholding_tax_amount=D(15), withholding_tax_currency="CAD"
            )
        ]
    )

    assert sub(aggregate, CASH, "withholding", "CAD").total == D(15)
    assert (CASH, "withholding", "USD") not in aggregate.subtotals
    assert sub(aggregate, CASH, "net", "USD").total is None


def test_the_order_of_the_results_never_changes_a_total() -> None:
    results = [
        dividend(
            gross_amount=D("0.1"), withholding_tax_amount=D("0.03"), withholding_tax_currency="USD"
        ),
        dividend(
            gross_amount=D("0.2"), withholding_tax_amount=D("0.07"), withholding_tax_currency="USD"
        ),
        dividend(gross_amount=D("0.7")),
        result("RETURN_OF_CAPITAL", amount=D("0.3")),
        result("INTEREST", currency="USD", amount=D("1.1")),
    ]
    baseline = aggregate_income(results)

    for permutation in itertools.islice(itertools.permutations(results), 0, 120, 7):
        assert aggregate_income(list(permutation)) == baseline
    random.Random(7).shuffle(results)
    assert aggregate_income(results) == baseline
    net = sub(baseline, CASH, "net", "USD")
    assert (net.known_sum, net.total) == (D("0.2"), None)
    assert sub(baseline, CASH, "gross", "USD").total == D("1.0")


def test_sums_are_exact_decimals() -> None:
    aggregate = aggregate_income([dividend(gross_amount=D("0.1")), dividend(gross_amount=D("0.2"))])

    total = sub(aggregate, CASH, "gross", "USD").total
    assert total == D("0.3") and isinstance(total, Decimal)


def test_a_stock_dividend_without_a_value_leaves_the_value_total_incomplete() -> None:
    aggregate = aggregate_income(
        [
            stock(quantity=D(2), reported_value_amount=D(30), reported_value_currency="USD"),
            stock(quantity=D(3)),
        ]
    )

    value = sub(aggregate, Category.STOCK_DIVIDEND, "reported_value", "USD")
    assert (
        value.known_sum,
        value.known_count,
        value.unknown_count,
        value.unscoped_unknown_count,
        value.total,
    ) == (D(30), 1, 0, 1, None)
    coverage = aggregate.coverage[Category.STOCK_DIVIDEND, "reported_value"]
    assert (
        coverage.event_count,
        coverage.known_count,
        coverage.unknown_count,
        coverage.unscoped_unknown_count,
        coverage.scopes,
        coverage.complete,
    ) == (2, 1, 0, 1, ("USD",), False)
    assert {scope for _, metric, scope in aggregate.subtotals if metric == "reported_value"} == {
        "USD"
    }
    quantity = sub(aggregate, Category.STOCK_DIVIDEND, "quantity", SYMBOL)
    assert (quantity.total, quantity.event_count) == (D(5), 2)


def test_cash_in_lieu_follows_the_same_rule() -> None:
    aggregate = aggregate_income(
        [stock(cash_in_lieu_amount=D("1.25"), cash_in_lieu_currency="CAD"), stock()]
    )

    cash = sub(aggregate, Category.STOCK_DIVIDEND, "cash_in_lieu", "CAD")
    assert (cash.known_sum, cash.total, cash.unscoped_unknown_count) == (D("1.25"), None, 1)
    assert not aggregate.coverage[Category.STOCK_DIVIDEND, "cash_in_lieu"].complete


def test_two_known_values_give_an_exact_complete_total() -> None:
    aggregate = aggregate_income(
        [
            stock(
                reported_value_amount=D("0.1"),
                reported_value_currency="USD",
                cash_in_lieu_amount=D("0.7"),
                cash_in_lieu_currency="USD",
            ),
            stock(
                reported_value_amount=D("0.2"),
                reported_value_currency="USD",
                cash_in_lieu_amount=D("0.1"),
                cash_in_lieu_currency="USD",
            ),
        ]
    )

    assert sub(aggregate, Category.STOCK_DIVIDEND, "reported_value", "USD").total == D("0.3")
    assert sub(aggregate, Category.STOCK_DIVIDEND, "cash_in_lieu", "USD").total == D("0.8")
    assert aggregate.coverage[Category.STOCK_DIVIDEND, "reported_value"].complete


@pytest.mark.parametrize(
    ("event_type", "category"),
    [("INTEREST", Category.INTEREST), ("OTHER_INCOME", Category.OTHER_INCOME)],
)
def test_a_missing_withholding_on_interest_is_unknown_not_zero(
    event_type: str, category: Category
) -> None:
    aggregate = aggregate_income(
        [
            result(
                event_type,
                currency="USD",
                amount=D(10),
                withholding_tax_amount=D(1),
                withholding_tax_currency="USD",
            ),
            result(event_type, currency="USD", amount=D(20)),
        ]
    )

    withholding = sub(aggregate, category, "withholding", "USD")
    assert (
        withholding.known_sum,
        withholding.known_count,
        withholding.unknown_count,
        withholding.unscoped_unknown_count,
        withholding.total,
        withholding.event_count,
    ) == (D(1), 1, 0, 1, None, 1)
    coverage = aggregate.coverage[category, "withholding"]
    assert (coverage.event_count, coverage.unscoped_unknown_count, coverage.complete) == (
        2,
        1,
        False,
    )
    total = sub(aggregate, category, "amount", "USD")
    assert (total.total, total.event_count) == (D(30), 2)


@pytest.mark.parametrize(
    ("event_type", "category"),
    [("INTEREST", Category.INTEREST), ("OTHER_INCOME", Category.OTHER_INCOME)],
)
def test_known_withholdings_in_one_currency_sum_exactly(
    event_type: str, category: Category
) -> None:
    aggregate = aggregate_income(
        [
            result(
                event_type,
                currency="CAD",
                amount=D(5),
                withholding_tax_amount=D("0.1"),
                withholding_tax_currency="CAD",
            ),
            result(
                event_type,
                currency="CAD",
                amount=D(5),
                withholding_tax_amount=D("0.2"),
                withholding_tax_currency="CAD",
            ),
        ]
    )

    withholding = sub(aggregate, category, "withholding", "CAD")
    assert (withholding.total, withholding.unscoped_unknown_count) == (D("0.3"), 0)


def test_a_value_with_no_currency_blocks_every_bucket_of_its_metric() -> None:
    aggregate = aggregate_income(
        [
            stock(reported_value_amount=D(30), reported_value_currency="USD"),
            stock(reported_value_amount=D(40), reported_value_currency="CAD"),
            stock(),
        ]
    )
    usd = sub(aggregate, Category.STOCK_DIVIDEND, "reported_value", "USD")
    cad = sub(aggregate, Category.STOCK_DIVIDEND, "reported_value", "CAD")
    assert (usd.known_sum, cad.known_sum) == (D(30), D(40))
    assert usd.total is None and cad.total is None
    assert usd.unscoped_unknown_count == cad.unscoped_unknown_count == 1

    aggregate = aggregate_income(
        [
            dividend(gross_amount=D(100)),
            dividend(currency="CAD", gross_amount=None, net_amount=D(50)),
        ]
    )
    assert sub(aggregate, CASH, "gross", "USD").total == D(100)
    cad_gross = sub(aggregate, CASH, "gross", "CAD")
    assert (cad_gross.total, cad_gross.unknown_count, cad_gross.unscoped_unknown_count) == (
        None,
        1,
        0,
    )


def test_a_value_nobody_gave_is_incomplete_rather_than_missing() -> None:
    aggregate = aggregate_income([stock(), stock(), result("INTEREST")])

    for category, metric in (
        (Category.STOCK_DIVIDEND, "reported_value"),
        (Category.STOCK_DIVIDEND, "cash_in_lieu"),
        (Category.INTEREST, "withholding"),
    ):
        assert not any(key[:2] == (category, metric) for key in aggregate.subtotals)
        coverage = aggregate.coverage[category, metric]
        assert coverage.known_count == 0
        assert coverage.unscoped_unknown_count == coverage.event_count > 0
        assert not coverage.complete and coverage.scopes == ()
    assert aggregate.coverage[Category.STOCK_DIVIDEND, "quantity"].complete


def test_any_order_of_incomplete_results_gives_the_same_aggregate() -> None:
    results = [
        stock(reported_value_amount=D(30), reported_value_currency="USD"),
        stock(),
        result("INTEREST"),
        result("OTHER_INCOME", withholding_tax_amount=D(1), withholding_tax_currency="USD"),
    ]
    baseline = aggregate_income(results)

    for permutation in itertools.permutations(results):
        assert aggregate_income(list(permutation)) == baseline
    with pytest.raises(ValueError, match="only once"):
        aggregate_income([*results, results[1]])
