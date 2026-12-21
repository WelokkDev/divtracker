from dataclasses import asdict
from decimal import Decimal

from sqlalchemy.orm import Session

from app.accounting.dates import plain_date
from app.adapters.market.base import Capability, MarketProvider, ProviderProfile
from app.db import upsert
from app.models import InstrumentProfile


def store_profile(
    session: Session, provider: MarketProvider, symbol_id: str, provider_symbol: str, today: str
) -> int:
    """Returns 1 when the provider said anything. A field it leaves out keeps its stored value."""
    if Capability.PROFILE in provider.lacks:
        return 0
    profile = provider.profile(provider_symbol)
    fields = {} if profile is None else _known(profile)
    if not fields:
        return 0
    upsert(
        session,
        InstrumentProfile,
        [{"symbol_id": symbol_id, **fields, "provider": provider.key}],
        keys=["symbol_id"],
    )
    return 1


def _known(profile: ProviderProfile) -> dict[str, object]:
    fields: dict[str, object] = {}
    for name, value in asdict(profile).items():
        if isinstance(value, str):
            value = value.strip() or None
        fields[name] = value
    ratio = fields["expense_ratio"]
    if not (isinstance(ratio, Decimal) and ratio.is_finite() and 0 <= ratio < 1):
        fields["expense_ratio"] = None
    try:
        plain_date(str(fields["inception_date"]), "inception_date")
    except ValueError:
        fields["inception_date"] = None
    if not str(fields["website"]).startswith(("https://", "http://")):
        fields["website"] = None
    return {name: value for name, value in fields.items() if value is not None}
