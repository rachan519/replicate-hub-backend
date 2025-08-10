from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.base import get_db
from app.db.models import User, Template, TemplateRun, LogEntry
from app.schemas.run import (
    TemplateRunCreate, TemplateRun as TemplateRunSchema,
    TemplateRunResponse, RunStatusResponse, LogEntry as LogEntrySchema
)
from app.api.deps import get_current_user
from app.workers.tasks import execute_template_run

router = APIRouter()


@router.post("/templates/{template_id}/run", response_model=TemplateRunSchema)
async def create_template_run(
    template_id: UUID,
    run_data: TemplateRunCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create and execute a template run"""
    # Get template
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    # Check access permissions
    if (template.workspace_id != current_user.workspace_id and 
        not template.featured and 
        template.author_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Create template run
    template_run = TemplateRun(
        template_id=template_id,
        user_id=current_user.id,
        input=run_data.input
    )
    
    db.add(template_run)
    db.commit()
    db.refresh(template_run)
    
    # Update template runs count
    template.runs_count = template.runs_count + 1
    db.commit()
    
    # Queue background task for execution
    background_tasks.add_task(execute_template_run, str(template_run.id))
    
    return template_run


@router.get("/", response_model=TemplateRunResponse)
async def get_template_runs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str = Query(None),
    template_id: UUID = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get template runs for current user"""
    query = db.query(TemplateRun).filter(TemplateRun.user_id == current_user.id)
    
    # Apply filters
    if status:
        query = query.filter(TemplateRun.status == status)
    
    if template_id:
        query = query.filter(TemplateRun.template_id == template_id)
    
    # Order by creation time (newest first)
    query = query.order_by(TemplateRun.created_at.desc())
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    runs = query.offset(offset).limit(per_page).all()
    
    total_pages = (total + per_page - 1) // per_page
    
    return TemplateRunResponse(
        runs=runs,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.get("/{run_id}", response_model=TemplateRunSchema)
async def get_template_run(
    run_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get template run by ID"""
    template_run = db.query(TemplateRun).filter(TemplateRun.id == run_id).first()
    
    if not template_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template run not found"
        )
    
    # Check if user owns this run
    if template_run.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return template_run


@router.delete("/{run_id}")
async def delete_template_run(
    run_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete/cancel template run"""
    template_run = db.query(TemplateRun).filter(TemplateRun.id == run_id).first()
    
    if not template_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template run not found"
        )
    
    # Check if user owns this run
    if template_run.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # If run is still pending or running, we can cancel it
    if template_run.status in ["pending", "running"]:
        template_run.status = "failed"
        template_run.error = "Cancelled by user"
        db.commit()
    
    # Delete the run and associated logs
    db.delete(template_run)
    db.commit()
    
    return {"message": "Template run deleted successfully"}


@router.get("/{run_id}/logs", response_model=List[LogEntrySchema])
async def get_template_run_logs(
    run_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get logs for a template run"""
    template_run = db.query(TemplateRun).filter(TemplateRun.id == run_id).first()
    
    if not template_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template run not found"
        )
    
    # Check if user owns this run
    if template_run.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    logs = db.query(LogEntry).filter(LogEntry.run_id == run_id).order_by(LogEntry.timestamp).all()
    return logs


@router.get("/{run_id}/status", response_model=RunStatusResponse)
async def get_template_run_status(
    run_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get template run status (for polling)"""
    template_run = db.query(TemplateRun).filter(TemplateRun.id == run_id).first()
    
    if not template_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template run not found"
        )
    
    # Check if user owns this run
    if template_run.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return RunStatusResponse(
        id=template_run.id,
        status=template_run.status,
        created_at=template_run.created_at,
        completed_at=template_run.completed_at
    )