from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass(slots=True)
class TodoList:
    owner_id: str
    name: str
    description: str
    id: UUID = field(default_factory=uuid4)
