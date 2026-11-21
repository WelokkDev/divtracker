from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.instruments.identity import clean_symbol
from app.routers.deps import ProviderDep, provider_errors

router = APIRouter(prefix="/market", tags=["market"])


class ProviderOut(BaseModel):
    key: str
    name: str
    synthetic: bool


class LookupIn(BaseModel):
    symbol: str


class ListingOut(BaseModel):
    symbol: str
    currency: str
    name: str | None


@router.get("/provider")
def get_provider_descriptor(provider: ProviderDep) -> ProviderOut:
    return ProviderOut(key=provider.key, name=provider.name, synthetic=provider.synthetic)


@router.post("/lookup")
def lookup(body: LookupIn, provider: ProviderDep) -> list[ListingOut]:
    symbol = clean_symbol(body.symbol)
    if symbol is None:
        raise HTTPException(422, "A ticker is 1 to 12 letters, digits, dots, or hyphens.")
    with provider_errors(provider):
        listings = provider.lookup(symbol)
    return [
        ListingOut(symbol=listing.symbol, currency=listing.currency, name=listing.name)
        for listing in listings
    ]
