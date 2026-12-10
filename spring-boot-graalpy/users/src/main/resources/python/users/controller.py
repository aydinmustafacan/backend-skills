from core import Controller, Request, created, delete, get, no_content, post, put
from security import Principal, requires
from users.service import UserService


class UserController(Controller):
    prefix = "/users"

    def __init__(self, users: UserService):
        self._users = users

    @requires(scopes=("users:read",), roles=("admin",))
    @get()
    def list_users(self, request: Request):
        return self._users.list_all()

    @requires(scopes=("users:read",))
    @get("/{id}")
    def find(self, request: Request):
        Principal.of(request).require_owner(request.int_param("id"))  # a user is the owner of their profile
        return self._users.get(request.int_param("id"))

    @requires(scopes=("users:write",), roles=("admin",))
    @post()
    def register(self, request: Request):
        body = request.json("name", "email")
        return created(self._users.register(body["name"], body["email"]))

    @requires(scopes=("users:write",))
    @put("/{id}")
    def rename(self, request: Request):
        Principal.of(request).require_owner(request.int_param("id"))
        return self._users.rename(request.int_param("id"), request.json("name")["name"])

    @requires(scopes=("users:write",), roles=("admin",))
    @delete("/{id}")
    def remove(self, request: Request):
        self._users.remove(request.int_param("id"))
        return no_content()
