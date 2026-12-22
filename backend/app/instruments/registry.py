import logging
from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, datetime
from functools import partial

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.adapters.market.base import Listing, MarketProvider
from app.clock import utc_today
from app.db import upsert
from app.instruments.corporate_actions import record_splits
from app.instruments.dividends import store_dividends
from app.instruments.history import top_up_history
from app.instruments.identity import make_symbol_id
from app.instruments.profiles import store_profile
from app.instruments.quotes import refresh_quotes
from app.models import Instrument, ProviderSymbol, Quote

logger = logging.getLogger(__name__)

TopUp = Callable[[Session, MarketProvider, str, str, str], int]
"""Stores one instrument's series from `(session, provider, symbol_id, provider_symbol, today)`."""

SPLITS = "splits"

SERIES: tuple[tuple[str, TopUp], ...] = (
    (SPLITS, record_splits),
    ("price history", top_up_history),
    ("dividends", store_dividends),
    ("profile", store_profile),
)
"""Every stored series, in order. A new or reactivated instrument fetches them all, and so
does the worker.

Splits come before price history, which fetches the full series after a split is recorded.
"""


class ListingTaken(Exception):
    """The provider's ticker already belongs to the instrument `symbol_id`."""

    def __init__(self, symbol_id: str) -> None:
        super().__init__(symbol_id)
        self.symbol_id = symbol_id


def ensure_instrument(
    session: Session, provider: MarketProvider, listing: Listing, need_splits: bool = False
) -> str:
    """The only way an instrument is created. Returns its `symbol_id`.

    A new instrument gets its first quote and every series here, so every caller must be allowed
    to call the provider: a POST, a worker job, or the seed. If any of them fails, the instrument
    is kept and the next refresh fills it in. With `need_splits`, a failed split fetch raises
    instead: a position computed before that refresh would miss its splits.
    """
    symbol_id = make_symbol_id(listing.symbol, listing.currency)
    owner = session.scalar(
        select(ProviderSymbol.symbol_id).where(
            ProviderSymbol.provider == provider.key,
            ProviderSymbol.provider_symbol == listing.provider_symbol,
            ProviderSymbol.symbol_id != symbol_id,
        )
    )
    if owner is not None:
        raise ListingTaken(owner)
    created = session.execute(
        insert(Instrument)
        .values(
            symbol_id=symbol_id,
            symbol=listing.symbol,
            currency=listing.currency,
            display_name=listing.name,
        )
        .on_conflict_do_nothing()
        .returning(Instrument.symbol_id)
    ).first()
    _map(session, provider.key, symbol_id, listing.provider_symbol)
    if created:
        for what, run in _fetches(session, provider, symbol_id, listing.provider_symbol):
            if need_splits and what == SPLITS:
                run()
            else:
                attempt(session, provider, symbol_id, what, run)
    return symbol_id


def refresh_each(
    session: Session,
    provider: MarketProvider,
    targets: Mapping[str, str],
    top_up: TopUp,
    what: str,
    today: str,
) -> int:
    """Run `top_up` for each `provider_symbol: symbol_id` still active, committing one at a time.

    A failure loses only that symbol, and an interrupted run keeps what it stored. An instrument
    deactivated during the run is skipped from then on.
    """
    stored = 0
    for provider_symbol, symbol_id in targets.items():
        if not session.scalar(select(Instrument.active).where(Instrument.symbol_id == symbol_id)):
            continue
        run = partial(top_up, session, provider, symbol_id, provider_symbol, today)
        stored += attempt(session, provider, symbol_id, what, run)
        session.commit()
    return stored


def refresh_history(session: Session, provider: MarketProvider, symbol_id: str) -> None:
    """Top up one active instrument's bars now, as the worker would. A failure is logged."""
    provider_symbol = _active_provider_symbol(session, provider, symbol_id)
    if provider_symbol is not None:
        run = partial(top_up_history, session, provider, symbol_id, provider_symbol, utc_today())
        attempt(session, provider, symbol_id, "price history", run)


def reload_instrument(session: Session, provider: MarketProvider, symbol_id: str) -> None:
    """Fetch one active instrument's quote and every series now, its price series in full.
    Raises when the provider fails, and then stores nothing."""
    provider_symbol = _active_provider_symbol(session, provider, symbol_id)
    if provider_symbol is not None:
        with session.begin_nested():
            for _, run in _fetches(session, provider, symbol_id, provider_symbol, full=True):
                run()


def _fetches(
    session: Session,
    provider: MarketProvider,
    symbol_id: str,
    provider_symbol: str,
    full: bool = False,
) -> Iterator[tuple[str, Callable[[], int]]]:
    """The quote, then every series, as `(what, run)`. `full` fetches the whole price series."""
    yield "quote", partial(refresh_quotes, session, provider, {provider_symbol: symbol_id})
    today = utc_today()
    history = partial(top_up_history, full=full)
    for what, top_up in SERIES:
        series = history if top_up is top_up_history else top_up
        yield what, partial(series, session, provider, symbol_id, provider_symbol, today)


def _active_provider_symbol(
    session: Session, provider: MarketProvider, symbol_id: str
) -> str | None:
    return session.scalar(
        select(ProviderSymbol.provider_symbol)
        .join(Instrument, Instrument.symbol_id == ProviderSymbol.symbol_id)
        .where(
            ProviderSymbol.provider == provider.key,
            ProviderSymbol.symbol_id == symbol_id,
            Instrument.active,
        )
    )


def attempt(
    session: Session, provider: MarketProvider, symbol_id: str, what: str, run: Callable[[], int]
) -> int:
    """`run()` in a savepoint. A failure is logged and loses only what `run` wrote."""
    try:
        with session.begin_nested():
            return run()
    except Exception as exc:
        logger.warning("no %s for %s from %s: %s", what, symbol_id, provider.name, exc)
        return 0


def find_listing(provider: MarketProvider, symbol: str, currency: str) -> Listing | None:
    return next(
        (
            listing
            for listing in provider.lookup(symbol)
            if (listing.symbol, listing.currency) == (symbol, currency)
        ),
        None,
    )


def provider_symbols(session: Session, provider: MarketProvider) -> dict[str, str]:
    """Every active instrument's ticker at `provider`, as `provider_symbol: symbol_id`.

    An instrument not yet mapped for this provider is looked up and mapped to the listing with
    its symbol and currency. One the provider does not list loses its quote, which came from
    another provider. One that fails to map keeps its quote. Both are tried again next time.
    """
    mapped = dict(
        session.execute(
            select(ProviderSymbol.provider_symbol, ProviderSymbol.symbol_id)
            .join(Instrument, Instrument.symbol_id == ProviderSymbol.symbol_id)
            .where(ProviderSymbol.provider == provider.key, Instrument.active)
        ).all()
    )
    unmapped = session.execute(
        select(Instrument.symbol_id, Instrument.symbol, Instrument.currency)
        .where(Instrument.active, Instrument.symbol_id.not_in(mapped.values()))
        .order_by(Instrument.symbol_id)
    ).all()
    unlisted: list[str] = []
    for symbol_id, symbol, currency in unmapped:
        try:
            listing = find_listing(provider, symbol, currency)
            if listing is None:
                logger.warning("%s is not listed by %s", symbol_id, provider.name)
                unlisted.append(symbol_id)
                continue
            with session.begin_nested():
                _map(session, provider.key, symbol_id, listing.provider_symbol)
        except Exception as exc:
            logger.warning("could not map %s at %s: %s", symbol_id, provider.name, exc)
            continue
        mapped[listing.provider_symbol] = symbol_id
    if unlisted:
        session.execute(
            update(Quote)
            .where(Quote.symbol_id.in_(unlisted))
            .values(price=None, previous_close=None, updated_at=datetime.now(UTC))
        )
    return mapped


def _map(session: Session, provider_key: str, symbol_id: str, provider_symbol: str) -> None:
    upsert(
        session,
        ProviderSymbol,
        [{"provider": provider_key, "symbol_id": symbol_id, "provider_symbol": provider_symbol}],
        keys=["provider", "symbol_id"],
    )
