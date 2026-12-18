from uuid import UUID

from app.core.errors import NotFoundError
from app.todos.description import DescriptionService
from app.todos.items.model import SHOPPING_TAG, TodoItem
from app.todos.items.repository import TodoItemRepository
from app.todos.items.schemas import CreateTodoItem, UpdateTodoItem
from app.todos.lists.service import TodoListService
from app.todos.ports import ShoppingList


class TodoItemService:
    def __init__(
        self,
        repository: TodoItemRepository,
        # Same module, other subdomain: a direct dependency is fine. Other modules only through ports.
        lists: TodoListService,
        descriptions: DescriptionService,
        shopping_list: ShoppingList,
    ) -> None:
        self._repository = repository
        self._lists = lists
        self._descriptions = descriptions
        self._shopping_list = shopping_list

    async def find_all(self, owner_id: str, list_id: UUID) -> list[TodoItem]:
        await self._lists.get(owner_id, list_id)
        return await self._repository.find_by_list(list_id)

    async def get(self, owner_id: str, list_id: UUID, item_id: UUID) -> TodoItem:
        await self._lists.get(owner_id, list_id)
        item = await self._repository.find(list_id, item_id)
        if item is None:
            raise NotFoundError("todo item")
        return item

    async def create(self, owner_id: str, list_id: UUID, command: CreateTodoItem) -> TodoItem:
        """An item tagged ``shopping`` also goes on the owner's shopping list. The two writes are not one
        transaction: if the second fails, the item exists and the error is returned."""
        await self._lists.get(owner_id, list_id)
        item = await self._repository.insert(
            TodoItem(
                list_id=list_id,
                title=command.title,
                description=self._descriptions.process(command.description),
                tags=tuple(sorted({tag for tag in command.tags if tag})),
            )
        )
        if SHOPPING_TAG in item.tags:
            await self._shopping_list.add(owner_id, item.title, command.quantity)
        return item

    async def update(self, owner_id: str, list_id: UUID, item_id: UUID, command: UpdateTodoItem) -> TodoItem:
        item = await self.get(owner_id, list_id, item_id)
        item.title = command.title
        item.description = self._descriptions.process(command.description)
        item.completed = command.completed
        return await self._repository.update(item)

    async def delete(self, owner_id: str, list_id: UUID, item_id: UUID) -> None:
        await self._lists.get(owner_id, list_id)
        if not await self._repository.delete(list_id, item_id):
            raise NotFoundError("todo item")
