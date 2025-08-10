from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class WorkspaceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255, pattern="^[a-z0-9-]+$")


class WorkspaceCreate(WorkspaceBase):
    pass


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=255, pattern="^[a-z0-9-]+$")


class WorkspaceInDB(WorkspaceBase):
    id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class Workspace(WorkspaceInDB):
    pass


class WorkspaceWithMembers(Workspace):
    owner: "UserBase"
    members: List["UserBase"] = []


class WorkspaceWithTemplates(Workspace):
    templates: List["TemplateBase"] = []


# Forward reference resolution
from app.schemas.user import UserBase
from app.schemas.template import TemplateBase
WorkspaceWithMembers.model_rebuild()
WorkspaceWithTemplates.model_rebuild()