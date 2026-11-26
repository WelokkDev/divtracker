import logging
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.adapters.market.base import Listing, MarketProvider
from app.db import upsert
from app.instruments.history import top_up_history, utc_today
from app.instruments.identity import make_symbol_id
from app.instruments.quotes import refresh_quotes
from app.models import Instrument, ProviderSymbol, Quote

logger = logging.getLogger(__name__)


class ListingTaken(Exception):
    """The provider's ticker already belongs to the instrument `symbol_id`."""

    def __init__(self, symbol_id: str) -> None:
        super().__init__(symbol_id)
        self.symbol_id = symbol_id


def ensure_instrument(session: Session, provider: MarketProvider, listing: Listing) -> str:
    """The only way an instrument is created. Returns its `symbol_id`.

    A new instrument gets its first quote and history here, so every caller must be allowed to
    call the provider: a POST, a worker job, or the seed. If either fails, the instrument is
    kept and the next refresh fills it in.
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
        try:
            with session.begin_nested():
                refresh_quotes(session, provider, {listing.provider_symbol: symbol_id})
        except Exception as exc:
            logger.warning("no first quote for %s from %s: %s", symbol_id, provider.name, exc)
        try:
            with session.begin_nested():
                top_up_history(session, provider, symbol_id, listing.provider_symbol, utc_today())
        except Exception as exc:
            logger.warning("no first history for %s from %s: %s", symbol_id, provider.name, exc)
    return symbol_id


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
    """Every instrument's ticker at `provider`, as `provider_symbol: symbol_id`.

    An instrument not yet mapped for this provider is looked up and mapped to the listing with
    its symbol and currency. One the provider does not list loses its quote, which came from
    another provider. One that fails to map keeps its quote. Both are tried again next time.
    """
    mapped = dict(
        session.execute(
            select(ProviderSymbol.provider_symbol, ProviderSymbol.symbol_id).where(
                ProviderSymbol.provider == provider.key
            )
        ).all()
    )
    unmapped = session.execute(
        select(Instrument.symbol_id, Instrument.symbol, Instrument.currency)
        .where(Instrument.symbol_id.not_in(mapped.values()))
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
