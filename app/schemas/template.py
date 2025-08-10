from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from uuid import UUID


# Agent Configuration Schema
class AgentConfiguration(BaseModel):
    agent_id: str = Field(..., min_length=1)
    role: Literal["system", "assistant", "user", "tool"] = Field(...)
    model_provider: Literal["replicate", "openai", "huggingface", "custom"] = Field(...)
    model_id: str = Field(..., min_length=1)
    prompt_template: str = Field(..., min_length=1)


# UI Input Configuration Schema
class UiInputConfig(BaseModel):
    id: str = Field(..., min_length=1)
    input_name: str = Field(..., min_length=1)
    input_type: Literal["string", "text", "number", "select", "boolean"] = Field(...)
    required: bool = False


# Runtime Settings Schema
class RuntimeSettings(BaseModel):
    max_run_seconds: int = Field(default=300, ge=1, le=3600)
    network_allowed: bool = False
    memory_limit_mb: int = Field(default=512, ge=128, le=8192)


class TemplateBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1, max_length=100)
    tags: List[str] = Field(default_factory=list)
    version: str = Field(default="1.0.0", max_length=50)


class TemplateCreate(TemplateBase):
    image: Optional[HttpUrl] = None
    agent_config: AgentConfiguration
    ui_inputs: List[UiInputConfig] = Field(default_factory=list)
    runtime_settings: RuntimeSettings


class TemplateUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, min_length=1)
    image: Optional[HttpUrl] = None
    category: Optional[str] = Field(None, min_length=1, max_length=100)
    tags: Optional[List[str]] = None
    version: Optional[str] = Field(None, max_length=50)
    agent_config: Optional[AgentConfiguration] = None
    ui_inputs: Optional[List[UiInputConfig]] = None
    runtime_settings: Optional[RuntimeSettings] = None
    featured: Optional[bool] = None


class TemplateInDB(TemplateBase):
    id: UUID
    image: Optional[str] = None
    author_id: UUID
    workspace_id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None
    runs_count: int = 0
    featured: bool = False
    agent_config: Dict[str, Any]
    ui_inputs: List[Dict[str, Any]]
    runtime_settings: Dict[str, Any]

    class Config:
        from_attributes = True


class Template(TemplateInDB):
    pass


class TemplateWithAuthor(Template):
    author: "UserBase"


class TemplateWithWorkspace(Template):
    workspace: "WorkspaceBase"


class TemplateWithRuns(Template):
    runs: List["TemplateRunBase"] = []


class TemplateCloneRequest(BaseModel):
    title: Optional[str] = None
    workspace_id: Optional[UUID] = None


class TemplateSearchResponse(BaseModel):
    templates: List[Template]
    total: int
    page: int
    per_page: int
    total_pages: int


class TemplateCategoriesResponse(BaseModel):
    categories: List[str]


# Forward reference resolution
from app.schemas.user import UserBase
from app.schemas.workspace import WorkspaceBase
from app.schemas.run import TemplateRunBase
TemplateWithAuthor.model_rebuild()
TemplateWithWorkspace.model_rebuild()
TemplateWithRuns.model_rebuild()