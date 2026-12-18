from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass(slots=True)
class Item:
    name: str
    unit_price_cents: int
    id: UUID = field(default_factory=uuid4)


def normalise_name(name: str) -> str:
    """Names compare ignoring case and repeated whitespace: " Oat  Milk" is "oat milk"."""
    return " ".join(name.split()).lower()
