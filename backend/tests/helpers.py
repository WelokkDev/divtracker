from decimal import Decimal

from sqlalchemy.orm import Session

from app.adapters.market.demo import DemoProvider
from app.instruments.fx import USD_CAD
from app.instruments.identity import split_symbol_id
from app.models import FxRate, Instrument

TODAY = "2026-03-10"
MAPL = "DEMO:MAPL@USD"
BRCH = "DEMO:BRCH@CAD"
TARGETS = {BRCH: "BRCH_CAD", MAPL: "MAPL_USD"}


class OtherProvider(DemoProvider):
    key = "other"


def add_instruments(session: Session, *symbol_ids: str) -> None:
    for symbol_id in symbol_ids:
        symbol, currency = split_symbol_id(symbol_id)
        session.add(Instrument(symbol_id=symbol_id, symbol=symbol, currency=currency))
    session.flush()


def add_usd_cad(session: Session, day: str, close: str) -> None:
    session.add(FxRate(pair=USD_CAD, date=day, close=Decimal(close), provider="demo"))
    session.flush()
