from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID, uuid4

from app.core.errors import BadRequestError
from app.shopping.items.model import normalise_name

MAX_QUANTITY = 1_000_000


class BasketStatus(StrEnum):
    OPEN = "open"
    CHECKED_OUT = "checked_out"


@dataclass(slots=True)
class BasketItem:
    name: str
    quantity: int
    unit_price_cents: int


@dataclass(slots=True)
class Basket:
    owner_id: str
    items: list[BasketItem] = field(default_factory=list)
    status: BasketStatus = BasketStatus.OPEN
    # Optimistic locking: a write only succeeds against the version it read.
    version: int = 0
    id: UUID = field(default_factory=uuid4)

    @property
    def total_cents(self) -> int:
        return sum(item.quantity * item.unit_price_cents for item in self.items)

    @property
    def item_count(self) -> int:
        return sum(item.quantity for item in self.items)

    def add(self, name: str, quantity: int, unit_price_cents: int) -> None:
        """Adds ``quantity`` of an item, merging with an item of the same name. A non-zero price replaces the
        item's price, so a priced add fills in an item added before the catalog knew it."""
        name = normalise_name(name)
        existing = next((item for item in self.items if item.name == name), None)
        if existing is None:
            self.items.append(BasketItem(name, quantity, unit_price_cents))
            return
        if existing.quantity + quantity > MAX_QUANTITY:
            raise BadRequestError("quantity is too large")
        existing.quantity += quantity
        if unit_price_cents > 0:
            existing.unit_price_cents = unit_price_cents

    def remove(self, name: str) -> bool:
        """Whether an item of that name was in the basket."""
        name = normalise_name(name)
        before = len(self.items)
        self.items = [item for item in self.items if item.name != name]
        return len(self.items) < before
