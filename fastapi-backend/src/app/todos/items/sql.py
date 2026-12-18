from uuid import UUID

from sqlalchemy import ForeignKey, String, Text, delete, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database
from app.todos.items.model import TodoItem
from app.todos.items.repository import TodoItemRepository


class TodoItemRow(Base):
    __tablename__ = "todo_items"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    list_id: Mapped[UUID] = mapped_column(ForeignKey("todo_lists.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSONB)
    completed: Mapped[bool]


def _entity(row: TodoItemRow) -> TodoItem:
    return TodoItem(
        list_id=row.list_id,
        title=row.title,
        description=row.description,
        tags=tuple(row.tags),
        completed=row.completed,
        id=row.id,
    )


class SqlTodoItemRepository(TodoItemRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def insert(self, item: TodoItem) -> TodoItem:
        async with self._database.transaction() as session:
            session.add(
                TodoItemRow(
                    id=item.id,
                    list_id=item.list_id,
                    title=item.title,
                    description=item.description,
                    tags=list(item.tags),
                    completed=item.completed,
                )
            )
        return item

    async def update(self, item: TodoItem) -> TodoItem:
        async with self._database.transaction() as session:
            await session.execute(
                update(TodoItemRow)
                .where(TodoItemRow.id == item.id)
                .values(
                    title=item.title,
                    description=item.description,
                    tags=list(item.tags),
                    completed=item.completed,
                )
            )
        return item

    async def find(self, list_id: UUID, item_id: UUID) -> TodoItem | None:
        async with self._database.transaction() as session:
            row = await session.scalar(
                select(TodoItemRow).where(TodoItemRow.id == item_id, TodoItemRow.list_id == list_id)
            )
            return _entity(row) if row is not None else None

    async def find_by_list(self, list_id: UUID) -> list[TodoItem]:
        async with self._database.transaction() as session:
            rows = await session.scalars(select(TodoItemRow).where(TodoItemRow.list_id == list_id))
            return [_entity(row) for row in rows]

    async def delete(self, list_id: UUID, item_id: UUID) -> bool:
        async with self._database.transaction() as session:
            deleted = await session.scalar(
                delete(TodoItemRow)
                .where(TodoItemRow.id == item_id, TodoItemRow.list_id == list_id)
                .returning(TodoItemRow.id)
            )
            return deleted is not None
