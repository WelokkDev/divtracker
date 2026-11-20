def make_symbol_id(symbol: str, currency: str) -> str:
    return f"{symbol}_{currency}"


def split_symbol_id(symbol_id: str) -> tuple[str, str]:
    symbol, _, currency = symbol_id.rpartition("_")
    if not symbol or not currency:
        raise ValueError(f"{symbol_id!r} is not SYMBOL_CURRENCY")
    return symbol, currency
