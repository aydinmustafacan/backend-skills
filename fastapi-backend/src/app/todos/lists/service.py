from uuid import UUID

from app.core.errors import DuplicateError, NotFoundError
from app.todos.description import DescriptionService
from app.todos.lists.model import TodoList
from app.todos.lists.repository import TodoListRepository
from app.todos.lists.schemas import CreateTodoList, UpdateTodoList

INBOX = "Inbox"


class TodoListService:
    def __init__(self, repository: TodoListRepository, descriptions: DescriptionService) -> None:
        self._repository = repository
        self._descriptions = descriptions

    async def find_all(self, owner_id: str) -> list[TodoList]:
        return await self._repository.find_by_owner(owner_id)

    async def get(self, owner_id: str, list_id: UUID) -> TodoList:
        """Another owner's list is "not found", which does not reveal that it exists."""
        todo_list = await self._repository.find(list_id)
        if todo_list is None or todo_list.owner_id != owner_id:
            raise NotFoundError("todo list")
        return todo_list

    async def create(self, owner_id: str, command: CreateTodoList) -> TodoList:
        todo_list = TodoList(
            owner_id=owner_id,
            name=command.name,
            description=self._descriptions.process(command.description),
        )
        try:
            return await self._repository.insert(todo_list)
        except DuplicateError:
            raise _name_taken(command.name) from None

    async def update(self, owner_id: str, list_id: UUID, command: UpdateTodoList) -> TodoList:
        todo_list = await self.get(owner_id, list_id)
        todo_list.name = command.name
        todo_list.description = self._descriptions.process(command.description)
        try:
            return await self._repository.update(todo_list)
        except DuplicateError:
            raise _name_taken(command.name) from None

    async def inbox(self, owner_id: str) -> TodoList:
        """The owner's "Inbox" list, created on first use: where todos made by other modules go."""
        return await self._repository.find_or_insert_by_owner_and_name(
            TodoList(
                owner_id=owner_id,
                name=INBOX,
                description=self._descriptions.process("Todos created for you by other parts of the app"),
            )
        )


def _name_taken(name: str) -> DuplicateError:
    return DuplicateError(f"you already have a list named '{name}'")
