from core import Controller, Request, ValidationError, created, delete, get, no_content, post
from security import Principal, requires
from todos.service import TodoService


class TodoController(Controller):
    prefix = "/todos"

    def __init__(self, todos: TodoService):
        self._todos = todos

    # Users see only their own todos (owner = the token's user id); admins see everyone's.

    @requires(scopes=("todos:read",))
    @get()
    def search(self, request: Request):
        done = request.query.get("done")
        if done not in (None, "true", "false"):
            raise ValidationError("'done' must be true or false")
        owner = Principal.of(request).owner_scope(request.int_query("owner_id"))
        return self._todos.search(owner, None if done is None else done == "true")

    @requires(scopes=("todos:read",))
    @get("/{id}")
    def find(self, request: Request):
        return self._todos.get(request.int_param("id"), owner_id=Principal.of(request).owner_scope())

    @requires(scopes=("todos:write",))
    @post()
    def create(self, request: Request):
        body = request.json("title")
        owner = Principal.of(request).owner_scope(request.int_field("owner_id") if "owner_id" in body else None)
        if owner is None:
            raise ValidationError("missing field: owner_id")  # an admin must say whose todo it is
        return created(self._todos.create(owner, body["title"], body.get("tags", []),
                                          request.int_field("quantity", default=1)))

    @requires(scopes=("todos:write",))
    @post("/{id}/complete")
    def complete(self, request: Request):
        return self._todos.complete(request.int_param("id"), owner_id=Principal.of(request).owner_scope())

    @requires(scopes=("todos:write",))
    @delete("/{id}")
    def remove(self, request: Request):
        self._todos.remove(request.int_param("id"), owner_id=Principal.of(request).owner_scope())
        return no_content()
