from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import Name
from app.shopping.basket.model import BasketStatus
from app.shopping.items.schemas import PriceCents


class AddBasketItem(BaseModel):
    name: Name
    quantity: Annotated[int, Field(ge=1, le=1000)] = 1
    # Without a price, the catalog price is used (0 when the catalog does not know the item).
    unit_price_cents: PriceCents | None = None


class BasketItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    quantity: int
    unit_price_cents: int


class BasketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: BasketStatus
    items: list[BasketItemResponse]
    item_count: int
    total_cents: int
