from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.validation import Description, Name


class CreateTodoList(BaseModel):
    name: Name
    description: Description


class UpdateTodoList(BaseModel):
    name: Name
    description: Description


class TodoListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
