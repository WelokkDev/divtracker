from collections.abc import Iterable, Sequence
from decimal import Decimal

import pytest

from app.accounting.positions import Cause, Event, Kind, Position, Split, Unknown, evaluate

D = Decimal
EVAL = "2026-01-01"


def event(
    kind: Kind, event_id: str, day: str, quantity: str, amount: str | None, order: int = 0
) -> Event:
    return Event(event_id, kind, day, D(quantity), None if amount is None else D(amount), order)


def buy(event_id: str, day: str, quantity: str, cost: str | None, order: int = 0) -> Event:
    return event(Kind.BUY, event_id, day, quantity, cost, order)


def sell(event_id: str, day: str, quantity: str, proceeds: str | None, order: int = 0) -> Event:
    return event(Kind.SELL, event_id, day, quantity, proceeds, order)


def split(day: str, old: str = "1", new: str = "2", action_id: str = "a1") -> Split:
    return Split(action_id, day, D(old), D(new))


def run(
    trades: Sequence[Event],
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
    assert position.realized_unknown is None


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
    assert position.realized_unknown


def test_selling_more_than_is_held_makes_the_quantity_unknown() -> None:
    position = run([buy("b1", "2024-01-02", "10", "100"), sell("s1", "2024-01-03", "15", "300")])

    assert (position.quantity, position.cost_basis, position.avg_cost) == (None, None, None)
    assert position.realized == {"s1": None}
    assert position.realized_unknown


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


def test_a_split_without_a_ratio_keeps_the_results_before_it() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "10", "100"),
            sell("s1", "2024-02-01", "4", "60"),
            sell("s2", "2024-07-01", "4", "60"),
        ],
        [Split("a1", "2024-06-01", None, None)],
    )

    assert position.quantity is None
    assert position.realized == {"s1": D(20), "s2": None}


def test_a_split_without_a_ratio_changes_nothing_once_the_position_is_closed() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), sell("s1", "2024-02-01", "10", "150")],
        [Split("a1", "2024-06-01", None, None)],
    )

    assert (position.quantity, position.realized) == (D(0), {"s1": D(50)})
    assert position.realized_unknown is None


ONE_FOR_THREE = split("2024-02-01", "3", "1")


@pytest.mark.parametrize(
    "sold", [["3.3333"], ["3.3334"], ["3.333"], ["0.3333", "3"], ["3", "0.3334"]]
)
def test_a_fraction_the_broker_rounded_still_closes_the_position(sold: list[str]) -> None:
    sales = [sell(f"s{n}", f"2024-03-0{n}", quantity, "60") for n, quantity in enumerate(sold, 1)]

    position = run([buy("b1", "2024-01-02", "10", "100"), *sales], [ONE_FOR_THREE])

    assert (position.quantity, position.cost_basis) == (D(0), D(0))
    assert sum(pnl or 0 for pnl in position.realized.values()) == 60 * len(sold) - 100


def test_splits_that_cancel_out_leave_the_original_quantity_to_sell() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), sell("s1", "2024-06-01", "10", "150")],
        [ONE_FOR_THREE, split("2024-04-01", "1", "3", "a2")],
    )

    assert (position.quantity, position.realized) == (D(0), {"s1": D(50)})


@pytest.mark.parametrize("sold", ["3", "3.3"])
def test_a_sale_stated_too_coarsely_to_be_rounding_leaves_the_fraction(sold: str) -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), sell("s1", "2024-03-01", sold, "60")],
        [ONE_FOR_THREE],
    )

    assert position.quantity == D(10) / 3 - D(sold)


@pytest.mark.parametrize(
    ("held", "sold"), [("10", "10.0001"), ("10.0001", "10.0002"), ("10", "11")]
)
def test_selling_a_stated_unit_too_many_is_never_taken_for_rounding(held: str, sold: str) -> None:
    position = run([buy("b1", "2024-01-02", held, "100"), sell("s1", "2024-03-01", sold, "150")])

    assert position.quantity is None


@pytest.mark.parametrize(
    ("culprit", "splits", "unresolved", "why"),
    [
        (
            sell("x", "2024-03-01", "11", "1"),
            [],
            [],
            Unknown(Cause.OVERDRAWN, "2024-03-01", Kind.SELL),
        ),
        (
            event(Kind.STOCK_DIVIDEND, "x", "2024-03-01", "1", None),
            [],
            [],
            Unknown(Cause.AMOUNT, "2024-03-01", Kind.STOCK_DIVIDEND),
        ),
        (
            event(Kind.RETURN_OF_CAPITAL, "x", "2024-03-01", "0", None),
            [],
            [],
            Unknown(Cause.AMOUNT, "2024-03-01", Kind.RETURN_OF_CAPITAL),
        ),
        (None, [Split("a1", "2024-03-01", None, None)], [], Unknown(Cause.SPLIT, "2024-03-01")),
        (None, [], ["2024-04-01", "2024-03-01"], Unknown(Cause.UNREADABLE, "2024-03-01")),
        (
            sell("x", "2024-03-01", "11", "1"),
            [],
            ["2024-04-01"],
            Unknown(Cause.OVERDRAWN, "2024-03-01", Kind.SELL),
        ),
    ],
)
def test_an_unknown_names_the_first_thing_that_caused_it(
    culprit: Event | None, splits: list[Split], unresolved: list[str], why: Unknown
) -> None:
    trades = [buy("b1", "2024-01-02", "10", "100"), buy("b2", "2024-05-01", "1", None)]

    position = run([*trades, culprit] if culprit else trades, splits, unresolved=unresolved)

    assert position.unknown == why


def test_a_sale_from_an_unknown_basis_blames_what_lost_the_basis() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "10", None),
            sell("s1", "2024-02-01", "10", "150"),
            buy("b2", "2024-03-01", "5", "50"),
        ]
    )

    assert position.unknown is None
    assert position.realized_unknown == Unknown(Cause.AMOUNT, "2024-01-02", Kind.BUY)


def test_a_sell_of_unknown_proceeds_has_unknown_pnl_and_keeps_the_pool() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000"), sell("s1", "2024-02-01", "40", None)])

    assert position.realized == {"s1": None}
    assert position.realized_unknown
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
        Kind("WITHDRAWAL")
    with pytest.raises(ValueError):
        buy("x", "2024-01-02T00:00:00", "1", "1")
    with pytest.raises(TypeError):
        Event("x", Kind.BUY, "2024-01-02", 5.0, None)  # type: ignore[arg-type]  # the refusal under test
    with pytest.raises(ValueError):
        event(Kind.TRANSFER_IN, "x", "2024-01-02", "0", None)
    with pytest.raises(ValueError):
        event(Kind.RETURN_OF_CAPITAL, "x", "2024-01-02", "1", "10")
    with pytest.raises(ValueError):
        event(Kind.STOCK_DIVIDEND, "x", "2024-01-02", "1", "-1")
    assert sell("x", "2024-01-02", "1", "-1").amount == D(-1)


def transfer_in(event_id: str, day: str, quantity: str, basis: str | None, order: int = 0) -> Event:
    return event(Kind.TRANSFER_IN, event_id, day, quantity, basis, order)


def transfer_out(event_id: str, day: str, quantity: str, order: int = 0) -> Event:
    return event(Kind.TRANSFER_OUT, event_id, day, quantity, None, order)


def stock_dividend(event_id: str, day: str, quantity: str, value: str | None) -> Event:
    return event(Kind.STOCK_DIVIDEND, event_id, day, quantity, value)


def return_of_capital(event_id: str, day: str, amount: str | None, order: int = 0) -> Event:
    return event(Kind.RETURN_OF_CAPITAL, event_id, day, "0", amount, order)


def test_a_transfer_in_without_basis_adds_shares_and_realizes_nothing() -> None:
    position = run([transfer_in("t1", "2024-01-02", "40", None)])

    assert (position.quantity, position.cost_basis) == (D(40), None)
    assert position.realized == {}


def test_a_transfer_in_with_its_basis_joins_the_pool() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), transfer_in("t1", "2024-01-03", "10", "300")]
    )

    assert (position.cost_basis, position.avg_cost) == (D(400), D(20))


def test_a_transfer_out_takes_its_share_of_the_basis_and_realizes_nothing() -> None:
    position = run([buy("b1", "2024-01-02", "100", "1000"), transfer_out("t1", "2024-03-01", "40")])

    assert (position.quantity, position.cost_basis) == (D(60), D(600))
    assert position.realized == {}
    assert position.realized_unknown is None


def test_a_pool_closed_by_a_transfer_starts_clean_and_keeps_realized_known() -> None:
    position = run(
        [
            transfer_in("t1", "2024-01-02", "5", None),
            transfer_out("t2", "2024-01-05", "5"),
            buy("b1", "2024-02-01", "3", "30"),
        ]
    )

    assert position.cost_basis == D(30)
    assert position.realized_unknown is None


def test_transferring_out_more_than_is_held_makes_the_quantity_unknown() -> None:
    position = run([buy("b1", "2024-01-02", "10", "100"), transfer_out("t1", "2024-01-03", "11")])

    assert position.quantity is None
    assert position.unknown == Unknown(Cause.OVERDRAWN, "2024-01-03", Kind.TRANSFER_OUT)
    assert position.realized == {}


def test_a_stock_dividend_adds_its_shares_and_their_value() -> None:
    position = run(
        [buy("b1", "2024-01-02", "100", "1000"), stock_dividend("d1", "2024-06-01", "5", "60")]
    )

    assert (position.quantity, position.cost_basis) == (D(105), D(1060))
    assert position.realized == {}


def test_a_stock_dividend_of_unknown_value_keeps_the_shares_and_loses_the_basis() -> None:
    position = run(
        [buy("b1", "2024-01-02", "100", "1000"), stock_dividend("d1", "2024-06-01", "5", None)]
    )

    assert (position.quantity, position.cost_basis) == (D(105), None)


def test_a_return_of_capital_lowers_the_basis_and_not_the_quantity() -> None:
    position = run(
        [buy("b1", "2024-01-02", "100", "1000"), return_of_capital("r1", "2024-06-01", "150")]
    )

    assert (position.quantity, position.cost_basis) == (D(100), D(850))
    assert position.realized == {}
    assert position.realized_unknown is None


def test_a_return_of_capital_above_the_basis_realizes_the_excess() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), return_of_capital("r1", "2024-06-01", "130")]
    )

    assert (position.cost_basis, position.avg_cost) == (D(0), D(0))
    assert position.realized == {"r1": D(30)}


def test_a_return_of_capital_on_an_unknown_basis_invents_nothing() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", None), return_of_capital("r1", "2024-06-01", "130")]
    )

    assert (position.quantity, position.cost_basis) == (D(10), None)
    assert position.realized == {"r1": None}
    assert position.realized_unknown


def test_a_return_of_capital_of_unknown_amount_loses_the_basis() -> None:
    position = run(
        [buy("b1", "2024-01-02", "10", "100"), return_of_capital("r1", "2024-06-01", None)]
    )

    assert (position.quantity, position.cost_basis) == (D(10), None)
    assert position.realized == {"r1": None}


def test_a_return_of_capital_of_unknown_amount_with_nothing_held_spares_the_next_basis() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "10", "100"),
            sell("s1", "2024-02-01", "10", "120"),
            return_of_capital("r1", "2024-02-15", None),
            buy("b2", "2024-03-01", "5", "50"),
        ]
    )

    assert (position.quantity, position.cost_basis) == (D(5), D(50))
    assert position.realized == {"s1": D(20), "r1": None}
    assert position.realized_unknown


def test_a_return_of_capital_after_the_quantity_is_lost_is_unknown() -> None:
    position = run(
        [
            buy("b1", "2024-01-02", "10", "100"),
            sell("s1", "2024-01-03", "11", "120"),
            return_of_capital("r1", "2024-06-01", "5"),
        ]
    )

    assert position.realized == {"s1": None, "r1": None}
