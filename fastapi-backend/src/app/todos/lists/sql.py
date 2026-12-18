from uuid import UUID

from sqlalchemy import String, Text, UniqueConstraint, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database, is_unique_violation
from app.core.errors import DuplicateError
from app.todos.lists.model import TodoList
from app.todos.lists.repository import TodoListRepository


class TodoListRow(Base):
    __tablename__ = "todo_lists"
    __table_args__ = (UniqueConstraint("owner_id", "name"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    # The unique (owner_id, name) index also serves lookups by owner.
    owner_id: Mapped[str] = mapped_column(String(36))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)


def _entity(row: TodoListRow) -> TodoList:
    return TodoList(owner_id=row.owner_id, name=row.name, description=row.description, id=row.id)


class SqlTodoListRepository(TodoListRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def insert(self, todo_list: TodoList) -> TodoList:
        try:
            async with self._database.transaction() as session:
                session.add(
                    TodoListRow(
                        id=todo_list.id,
                        owner_id=todo_list.owner_id,
                        name=todo_list.name,
                        description=todo_list.description,
                    )
                )
        except IntegrityError as error:
            if is_unique_violation(error):
                raise DuplicateError() from None
            raise
        return todo_list

    async def update(self, todo_list: TodoList) -> TodoList:
        try:
            async with self._database.transaction() as session:
                await session.execute(
                    update(TodoListRow)
                    .where(TodoListRow.id == todo_list.id)
                    .values(name=todo_list.name, description=todo_list.description)
                )
        except IntegrityError as error:
            if is_unique_violation(error):
                raise DuplicateError() from None
            raise
        return todo_list

    async def find(self, list_id: UUID) -> TodoList | None:
        async with self._database.transaction() as session:
            row = await session.get(TodoListRow, list_id)
            return _entity(row) if row is not None else None

    async def find_by_owner(self, owner_id: str) -> list[TodoList]:
        async with self._database.transaction() as session:
            rows = await session.scalars(
                select(TodoListRow).where(TodoListRow.owner_id == owner_id).order_by(TodoListRow.name)
            )
            return [_entity(row) for row in rows]

    async def find_or_insert_by_owner_and_name(self, todo_list: TodoList) -> TodoList:
        try:
            return await self.insert(todo_list)
        except DuplicateError:
            # It exists, perhaps inserted by a concurrent request a moment ago.
            async with self._database.transaction() as session:
                row = await session.scalar(
                    select(TodoListRow).where(
                        TodoListRow.owner_id == todo_list.owner_id, TodoListRow.name == todo_list.name
                    )
                )
            if row is None:
                raise
            return _entity(row)
