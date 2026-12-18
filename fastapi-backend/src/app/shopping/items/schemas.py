from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import Name

PriceCents = Annotated[int, Field(ge=0, le=100_000_000)]


class CreateItem(BaseModel):
    name: Name
    unit_price_cents: PriceCents


class RepriceItem(BaseModel):
    unit_price_cents: PriceCents


class ItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    unit_price_cents: int
