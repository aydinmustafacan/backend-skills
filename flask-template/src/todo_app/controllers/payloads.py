"""HTTP request and response shapes, kept separate from the domain entities."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StrictBool,
    StringConstraints,
)

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
LongText = Annotated[str, StringConstraints(max_length=10_000)]

# Default for PATCH fields that may be omitted but not null. Pydantic doesn't validate
# defaults, so omitting the field works, while an explicit null fails the field's type.
UNSET: Any = None


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PageParams(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class Register(RequestBody):
    email: EmailStr
    # The upper bound stops very long inputs from being used to tie up the hasher.
    password: SecretStr = Field(min_length=12, max_length=128)


class Login(RequestBody):
    """Length is the only check here. Applying the password or email rules to logins would
    lock out accounts created before a rule changed."""

    email: str = Field(max_length=254)
    password: SecretStr = Field(max_length=128)


class RefreshTokenBody(RequestBody):
    refresh_token: SecretStr = Field(min_length=1, max_length=512)


class CreateTodoList(RequestBody):
    name: ShortText


class UpdateTodoList(RequestBody):
    """Omitted fields stay unchanged."""

    name: ShortText = UNSET


class CreateTodoItem(RequestBody):
    title: ShortText
    description: LongText | None = None


class UpdateTodoItem(RequestBody):
    """Omitted fields stay unchanged. `description` alone may be null, which clears it."""

    title: ShortText = UNSET
    description: LongText | None = None
    completed: StrictBool = UNSET


class ResponseBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserResponse(ResponseBody):
    id: str
    email: str
    created_at: datetime


class TokenPairResponse(ResponseBody):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class TodoListResponse(ResponseBody):
    id: str
    name: str
    created_at: datetime
    updated_at: datetime


class TodoItemResponse(ResponseBody):
    id: str
    list_id: str
    title: str
    description: str | None
    completed: bool
    created_at: datetime
    updated_at: datetime
