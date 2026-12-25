from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.accounting.positions import Side
from app.activity.writer import Scope, record
from app.models import Activity, TradeDetail
from app.models.activity import FxSource


@dataclass(frozen=True)
class TradeEntry:
    """Price and commission are in the instrument's currency."""

    account_id: int
    symbol_id: str
    side: Side
    date: str
    quantity: Decimal
    price: Decimal
    commission: Decimal
    fx_rate_to_cad: Decimal
    fx_rate_source: FxSource


def record_trade(session: Session, entry: TradeEntry, now: datetime) -> Activity:
    """An active trade with the same side, instrument, date, and economics is refused."""
    gross = entry.quantity * entry.price
    facts = {
        "quantity": entry.quantity,
        "unit_price": entry.price,
        "commission": entry.commission,
        "total_cost": gross + entry.commission if entry.side == Side.BUY else None,
        "net_proceeds": gross - entry.commission if entry.side == Side.SELL else None,
        "fx_rate_to_cad": entry.fx_rate_to_cad,
        "fx_rate_source": entry.fx_rate_source,
    }
    scope = Scope(entry.account_id, entry.symbol_id, entry.side, entry.date)
    duplicate = (
        f"This {entry.side} is already recorded on {entry.date}. Enter repeated fills of one day "
        "as one trade."
    )
    return record(session, scope, TradeDetail, facts, now, duplicate)
