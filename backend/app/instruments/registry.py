import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.adapters.market.base import Listing, MarketProvider
from app.instruments.quotes import refresh_quotes
from app.models import Instrument, ProviderSymbol

logger = logging.getLogger(__name__)


def ensure_instrument(session: Session, provider: MarketProvider, listing: Listing) -> str:
    """The only way an instrument is created. Returns its `symbol_id`.

    A new instrument gets its first quote here, so every caller must be allowed to call the
    provider: a POST, a worker job, or the seed.
    """
    symbol_id = f"{listing.symbol}_{listing.currency}"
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
        refresh_quotes(session, provider, {listing.provider_symbol: symbol_id})
    return symbol_id


def provider_symbols(session: Session, provider: MarketProvider) -> dict[str, str]:
    """Every instrument's ticker at `provider`, as `provider_symbol: symbol_id`.

    An instrument not yet mapped for this provider is looked up and mapped to the listing with
    its symbol and currency. One the provider does not list, or that fails to map, stays
    unmapped and is tried again next time.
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
    for symbol_id, symbol, currency in unmapped:
        try:
            listing = next(
                (
                    listing
                    for listing in provider.lookup(symbol)
                    if (listing.symbol, listing.currency) == (symbol, currency)
                ),
                None,
            )
            if listing is None:
                logger.warning("%s is not listed by %s", symbol_id, provider.name)
                continue
            with session.begin_nested():
                _map(session, provider.key, symbol_id, listing.provider_symbol)
        except Exception as exc:
            logger.warning("could not map %s at %s: %s", symbol_id, provider.name, exc)
            continue
        mapped[listing.provider_symbol] = symbol_id
    return mapped


def _map(session: Session, provider_key: str, symbol_id: str, provider_symbol: str) -> None:
    stmt = insert(ProviderSymbol).values(
        provider=provider_key, symbol_id=symbol_id, provider_symbol=provider_symbol
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[ProviderSymbol.provider, ProviderSymbol.symbol_id],
            set_={"provider_symbol": stmt.excluded.provider_symbol},
        )
    )
