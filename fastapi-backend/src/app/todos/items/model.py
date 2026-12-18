from dataclasses import dataclass, field
from uuid import UUID, uuid4

SHOPPING_TAG = "shopping"


@dataclass(slots=True)
class TodoItem:
    list_id: UUID
    title: str
    description: str
    tags: tuple[str, ...] = ()
    completed: bool = False
    id: UUID = field(default_factory=uuid4)
