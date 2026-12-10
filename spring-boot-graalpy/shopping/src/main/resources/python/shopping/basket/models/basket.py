from dataclasses import dataclass, field

OPEN, CHECKED_OUT = "open", "checked_out"


@dataclass
class BasketItem:
    name: str
    quantity: int
    unit_price: float


@dataclass
class Basket:
    owner_id: int
    items: list[BasketItem] = field(default_factory=list)
    status: str = OPEN
    total: float = 0.0
    version: int = 0  # optimistic locking: concurrent read-modify-writes cannot overwrite each other
    id: int | None = None

    def item(self, name: str) -> BasketItem | None:
        return next((i for i in self.items if i.name.lower() == name.strip().lower()), None)

    def recalculate(self) -> None:
        self.total = round(sum(i.quantity * i.unit_price for i in self.items), 2)
