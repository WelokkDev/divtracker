"""Demo instruments and a starter watchlist: `uv run python -m app.seed`."""

import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.market.demo import LISTINGS, DemoProvider
from app.config import get_settings
from app.db import SessionLocal
from app.instruments.registry import ensure_instrument
from app.models import Watchlist, WatchlistItem

STARTER_NAME = "Income"
STARTER_ITEMS = ("MAPL_CAD", "BRCH_CAD", "SPRC_CAD", "OAKU_USD", "CDAR.B_CAD")


def seed(session: Session) -> bool:
    """Fill a database that has no watchlists. Returns whether it wrote anything."""
    if session.scalar(select(Watchlist.id).limit(1)) is not None:
        return False
    provider = DemoProvider()
    for listing in LISTINGS.values():
        ensure_instrument(session, provider, listing)
    watchlist = Watchlist(name=STARTER_NAME)
    session.add(watchlist)
    session.flush()
    session.add_all(
        WatchlistItem(watchlist_id=watchlist.id, symbol_id=symbol_id) for symbol_id in STARTER_ITEMS
    )
    return True


def main() -> None:
    if get_settings().market_provider != "demo":
        sys.exit("refusing to seed: fictional instruments only belong with MARKET_PROVIDER=demo")
    with SessionLocal.begin() as session:
        print("seeded" if seed(session) else "already has watchlists, nothing to do")


if __name__ == "__main__":
    main()
