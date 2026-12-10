from dataclasses import dataclass, field

SHOPPING_TAG = "shopping"


@dataclass
class Todo:
    owner_id: int
    title: str
    tags: list[str] = field(default_factory=list)
    done: bool = False
    id: int | None = None
