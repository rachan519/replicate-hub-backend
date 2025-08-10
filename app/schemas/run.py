from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from uuid import UUID


class LogEntryBase(BaseModel):
    level: Literal["info", "warn", "error"]
    message: str = Field(..., min_length=1)


class LogEntryCreate(LogEntryBase):
    run_id: UUID


class LogEntryInDB(LogEntryBase):
    id: UUID
    run_id: UUID
    timestamp: datetime

    class Config:
        from_attributes = True


class LogEntry(LogEntryInDB):
    pass


class TemplateRunBase(BaseModel):
    template_id: UUID
    input: Dict[str, Any] = Field(..., description="Input parameters for the template run")


class TemplateRunCreate(TemplateRunBase):
    pass


class TemplateRunUpdate(BaseModel):
    status: Optional[Literal["pending", "running", "completed", "failed"]] = None
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    completed_at: Optional[datetime] = None


class TemplateRunInDB(TemplateRunBase):
    id: UUID
    user_id: UUID
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TemplateRun(TemplateRunInDB):
    pass


class TemplateRunWithTemplate(TemplateRun):
    template: "TemplateBase"


class TemplateRunWithLogs(TemplateRun):
    logs: List[LogEntry] = []


class TemplateRunWithUser(TemplateRun):
    user: "UserBase"


class TemplateRunResponse(BaseModel):
    runs: List[TemplateRun]
    total: int
    page: int
    per_page: int
    total_pages: int


class RunStatusResponse(BaseModel):
    id: UUID
    status: Literal["pending", "running", "completed", "failed"]
    created_at: datetime
    completed_at: Optional[datetime] = None
    progress: Optional[float] = Field(None, ge=0.0, le=1.0, description="Progress percentage (0.0 to 1.0)")


# Forward reference resolution
from app.schemas.template import TemplateBase
from app.schemas.user import UserBase
TemplateRunWithTemplate.model_rebuild()
TemplateRunWithUser.model_rebuild()