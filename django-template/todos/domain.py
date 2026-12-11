"""To-do domain objects and their rules. Plain Python: no Django, no database.

Ids are UUIDs generated here rather than by the database, so domain objects look
the same in every store. They are immutable: a change produces a new instance.
"""

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from core.exceptions import NotFoundError, ValidationError

MAX_TITLE_LENGTH = 200


class TodoListNotFound(NotFoundError):
    code = "todo_list_not_found"
    default_message = "To-do list not found."


class TodoItemNotFound(NotFoundError):
    code = "todo_item_not_found"
    default_message = "To-do item not found."


def _clean_title(title: str) -> str:
    cleaned = title.strip()
    if not cleaned:
        raise ValidationError("Title must not be blank.")
    if len(cleaned) > MAX_TITLE_LENGTH:
        raise ValidationError(f"Title must be at most {MAX_TITLE_LENGTH} characters.")
    return cleaned


@dataclass(frozen=True, slots=True)
class TodoList:
    id: UUID
    owner_id: UUID
    title: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(cls, owner_id: UUID, title: str) -> "TodoList":
        now = datetime.now(UTC)
        return cls(
            id=uuid4(),
            owner_id=owner_id,
            title=_clean_title(title),
            created_at=now,
            updated_at=now,
        )

    def renamed(self, title: str) -> "TodoList":
        return replace(self, title=_clean_title(title), updated_at=datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class TodoItem:
    id: UUID
    list_id: UUID
    title: str
    completed: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(cls, list_id: UUID, title: str) -> "TodoItem":
        now = datetime.now(UTC)
        return cls(
            id=uuid4(),
            list_id=list_id,
            title=_clean_title(title),
            completed=False,
            created_at=now,
            updated_at=now,
        )

    def changed(self, title: str | None = None, completed: bool | None = None) -> "TodoItem":
        return replace(
            self,
            title=self.title if title is None else _clean_title(title),
            completed=self.completed if completed is None else completed,
            updated_at=datetime.now(UTC),
        )
