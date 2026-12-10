from core import Repository
from todos.models import Todo


class TodoRepository(Repository[Todo]):
    collection = "todos"
