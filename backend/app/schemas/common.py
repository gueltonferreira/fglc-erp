from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar('T')


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    skip: int = 0
    limit: int = Field(default=50, le=200)


class MessageResponse(BaseModel):
    message: str
