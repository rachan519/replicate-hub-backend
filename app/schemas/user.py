from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from uuid import UUID


class UserBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)


class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    avatar: Optional[str] = None


class UserInDB(UserBase):
    id: UUID
    avatar: Optional[str] = None
    workspace_id: Optional[UUID] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class User(UserInDB):
    pass


class UserWithWorkspace(User):
    workspace: Optional["WorkspaceBase"] = None


# Forward reference resolution
from app.schemas.workspace import WorkspaceBase
UserWithWorkspace.model_rebuild()