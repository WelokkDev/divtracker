from collections.abc import Iterable, Sequence
from decimal import Decimal

import pytest

from app.accounting.positions import Position, Side, Split, Trade, evaluate

D = Decimal
EVAL = "2026-01-01"


def buy(event_id: str, day: str, quantity: str, cost: str | None, order: int = 0) -> Trade:
    return Trade(event_id, Side.BUY, day, D(quantity), None if cost is None else D(cost), order)


def sell(event_id: str, day: str, quantity: str, proceeds: str | None, order: int = 0) -> Trade:
    amount = None if proceeds is None else D(proceeds)
    return Trade(event_id, Side.SELL, day, D(quantity), amount, order)


def split(day: str, old: str = "1", new: str = "2", action_id: str = "a1") -> Split:
    return Split(action_id, day, D(old), D(new))


def run(
    trades: Sequence[Trade],
    splits: Iterable[Split] = (),
    evaluation_date: str = EVAL,
    unresolved: Iterable[str] = (),
) -> Position:
    return evaluate(trades, splits, evaluation_date, unresolved)


def test_a_buy_sets_quantity_basis_and_average_cost() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1005")])

    assert (position.quantity, position.cost_basis, position.avg_cost) == (
        D(100),
        D(1005),
        D("10.05"),
    )
    assert position.realized == {}
    assert position.realized_known


def test_realized_pnl_is_net_proceeds_less_the_basis_sold() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000"), sell("s1", "2024-02-01", "50", "743")])

    assert position.realized == {"s1": D(243)}
    assert (position.quantity, position.cost_basis) == (D(50), D(500))


def test_a_buy_of_unknown_cost_keeps_quantity_and_loses_basis() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000"), buy("b2", "2024-01-03", "20", None)])

    assert position.quantity == D(120)
    assert (position.cost_basis, position.avg_cost) == (None, None)


def test_a_pool_that_closes_starts_clean_but_lifetime_realized_stays_unknown() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "100", None),
            sell("s1", "2024-02-01", "100", "1500"),
            buy("b2", "2024-03-01", "10", "250"),
        ]
    )

    assert position.realized == {"s1": None}
    assert (position.quantity, position.cost_basis, position.avg_cost) == (D(10), D(250), D(25))
    assert not position.realized_known


def test_selling_more_than_is_held_makes_the_quantity_unknown() -> None:
    position = run([buy("b1", "2024-01-02", "10", "100"), sell("s1", "2024-01-03", "15", "300")])

    assert (position.quantity, position.cost_basis, position.avg_cost) == (None, None, None)
    assert position.realized == {"s1": None}
    assert not position.realized_known


def test_an_oversell_withdraws_earlier_results_and_nothing_later_restores_them() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "10", "100"),
            sell("s1", "2024-01-03", "5", "60"),
            sell("s2", "2024-01-04", "8", "90"),
            buy("b2", "2024-02-01", "100", "1000"),
            sell("s3", "2024-03-01", "1", "12"),
        ]
    )

    assert position.quantity is None
    assert position.realized == {"s1": None, "s2": None, "s3": None}


def test_a_first_trade_that_sells_makes_the_quantity_unknown() -> None:
    position = run([sell("s1", "2024-01-03", "5", "50")])

    assert position.quantity is None
    assert position.realized == {"s1": None}


def test_a_split_after_the_last_trade_still_applies() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000")], [split("2025-06-01")])

    assert (position.quantity, position.cost_basis, position.avg_cost) == (D(200), D(1000), D(5))


def test_a_split_applies_before_a_trade_on_its_date() -> None:
    position = run(
        [buy("b1", "2024-01-02", "100", "1000"), sell("s1", "2024-03-01", "150", "900")],
        [split("2024-03-01")],
    )

    assert position.quantity == D(50)
    assert position.realized == {"s1": D(150)}
    assert position.cost_basis == D(250)


def test_a_split_scales_only_what_was_held_before_it() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), buy("b2", "2024-05-01", "10", "50")],
        [split("2024-04-01", "1", "3")],
    )

    assert (position.quantity, position.cost_basis) == (D(40), D(150))


def test_what_is_dated_after_the_evaluation_date_is_ignored() -> None:
    trades = [buy("b1", "2024-01-02", "100", "1000"), sell("s1", "2026-02-01", "100", "2000")]

    position = run(trades, [split("2026-06-01")], evaluation_date="2026-01-01")

    assert position.quantity == D(100)
    assert position.realized == {}


def test_a_reverse_split_scales_down_and_keeps_the_basis() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000")], [split("2024-06-01", "10", "1")])

    assert (position.quantity, position.avg_cost) == (D(10), D(100))


@pytest.mark.parametrize(("old", "new"), [(D(0), D(2)), (None, D(2)), (D(1), None)])
def test_a_split_without_a_usable_ratio_makes_the_quantity_unknown(
    old: Decimal | None, new: Decimal | None
) -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000")], [Split("a1", "2024-06-01", old, new)])

    assert position.quantity is None


def test_a_sell_of_unknown_proceeds_has_unknown_pnl_and_keeps_the_pool() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000"), sell("s1", "2024-02-01", "40", None)])

    assert position.realized == {"s1": None}
    assert not position.realized_known
    assert (position.quantity, position.cost_basis) == (D(60), D(600))


def test_the_order_breaks_a_same_day_tie_whatever_the_input_order() -> None:
    trades = [
        sell("z-sell", "2024-01-02", "10", "200", order=2),
        buy("a-buy", "2024-01-02", "10", "100", order=1),
        buy("later", "2024-01-05", "1", "20", order=0),
    ]

    forward, backward = run(trades), run(trades[::-1])

    assert forward == backward
    assert forward.realized == {"z-sell": D(100)}


def test_the_event_id_breaks_a_full_tie() -> None:
    a, b = buy("a", "2024-01-02", "1", "10"), sell("b", "2024-01-02", "1", "12")

    assert run([b, a]) == run([a, b])
    assert run([b, a]).realized == {"b": D(2)}


def test_an_unresolved_date_on_or_before_the_evaluation_date_makes_everything_unknown() -> None:
    trades = [buy("b1", "2024-01-02", "10", "100")]

    assert run(trades, unresolved=["2024-02-01"], evaluation_date="2024-03-01").quantity is None
    earlier = run(trades, unresolved=["2024-02-01"], evaluation_date="2024-01-15")
    assert earlier.quantity == D(10)


def test_an_empty_history_is_a_known_zero() -> None:
    position = run([])

    assert (position.quantity, position.cost_basis, position.avg_cost) == (D(0), D(0), None)


def test_the_engine_refuses_signed_floating_or_malformed_input() -> None:
    with pytest.raises(ValueError):
        buy("x", "2024-01-02", "-5", "10")
    with pytest.raises(ValueError):
        buy("x", "2024-01-02", "1", "-10")
    with pytest.raises(ValueError):
        Side("WITHDRAWAL")
    with pytest.raises(ValueError):
        buy("x", "2024-01-02T00:00:00", "1", "1")
    with pytest.raises(TypeError):
        Trade("x", Side.BUY, "2024-01-02", 5.0, None)  # type: ignore[arg-type]  # the refusal under test
