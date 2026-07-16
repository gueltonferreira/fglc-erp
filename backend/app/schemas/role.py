from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    module: str
    is_active: bool


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: str | None = None
    is_active: bool
    is_system: bool = False
    created_at: datetime
    updated_at: datetime


class RoleDetailResponse(RoleResponse):
    permissions: list[PermissionResponse] = []


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50, pattern=r'^[a-z][a-z0-9_]*$')
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=2000)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class RolePermissionsUpdate(BaseModel):
    permission_codes: list[str] = Field(default_factory=list)
