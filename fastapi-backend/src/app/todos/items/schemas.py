from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import Description, Name, Tag


class CreateTodoItem(BaseModel):
    title: Name
    description: Description
    tags: Annotated[list[Tag], Field(max_length=20)] = []
    # Only used when the item is tagged "shopping": how many go on the shopping list.
    quantity: Annotated[int, Field(ge=1, le=1000)] = 1


class UpdateTodoItem(BaseModel):
    title: Name
    description: Description
    completed: bool


class TodoItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    list_id: UUID
    title: str
    description: str
    tags: list[str]
    completed: bool
