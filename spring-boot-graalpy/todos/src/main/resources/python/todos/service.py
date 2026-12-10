from core import NotFoundError, ValidationError
from todos.models import SHOPPING_TAG, Todo
from todos.ports import ShoppingList
from todos.repository import TodoRepository


class TodoService:
    def __init__(self, todos: TodoRepository, shopping_list: ShoppingList):
        self._todos = todos
        self._shopping_list = shopping_list

    def create(self, owner_id: int, title: str, tags: list[str] | None = None, quantity: int = 1) -> Todo:
        title = title.strip()
        if not title:
            raise ValidationError("title must not be empty")
        todo = self._todos.save(Todo(owner_id, title, sorted({t.strip().lower() for t in tags or [] if t.strip()})))
        if SHOPPING_TAG in todo.tags:
            self._shopping_list.add(owner_id, title, quantity)
        return todo

    def get(self, todo_id: int, owner_id: int | None = None) -> Todo:
        """`owner_id`: only find the todo if it belongs to this owner (someone else's todo is "not found", which
        does not reveal that it exists). None: any owner."""
        todo = self._todos.find(todo_id)
        if todo is None or (owner_id is not None and todo.owner_id != owner_id):
            raise NotFoundError.of("todo", todo_id)
        return todo

    def search(self, owner_id: int | None = None, done: bool | None = None) -> list[Todo]:
        criteria = {k: v for k, v in {"owner_id": owner_id, "done": done}.items() if v is not None}
        return self._todos.find_all(**criteria)

    def complete(self, todo_id: int, owner_id: int | None = None) -> Todo:
        todo = self.get(todo_id, owner_id)
        todo.done = True
        return self._todos.save(todo)

    def remove(self, todo_id: int, owner_id: int | None = None) -> None:
        if owner_id is not None:
            self.get(todo_id, owner_id)
        if not self._todos.delete(todo_id):
            raise NotFoundError.of("todo", todo_id)
