import pytest

from app.instruments.identity import make_symbol_id, split_symbol_id


def test_a_symbol_id_splits_back_into_symbol_and_currency() -> None:
    assert split_symbol_id(make_symbol_id("CDAR.B", "CAD")) == ("CDAR.B", "CAD")


@pytest.mark.parametrize("symbol_id", ["MAPL", "_CAD", "MAPL_"])
def test_a_malformed_symbol_id_is_refused(symbol_id: str) -> None:
    with pytest.raises(ValueError):
        split_symbol_id(symbol_id)
