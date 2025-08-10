from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from uuid import UUID

from app.db.base import get_db
from app.db.models import User, Template, Workspace
from app.schemas.template import (
    TemplateCreate, TemplateUpdate, Template as TemplateSchema,
    TemplateWithAuthor, TemplateSearchResponse, TemplateCategoriesResponse,
    TemplateCloneRequest
)
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/", response_model=TemplateSearchResponse)
async def get_templates(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    category: Optional[str] = Query(None),
    featured: Optional[bool] = Query(None),
    workspace_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get templates with filtering and pagination"""
    query = db.query(Template)
    
    # Apply filters
    if category:
        query = query.filter(Template.category == category)
    
    if featured is not None:
        query = query.filter(Template.featured == featured)
    
    if workspace_id:
        # Check if user has access to this workspace
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not workspace or (workspace.owner_id != current_user.id and current_user.workspace_id != workspace_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this workspace"
            )
        query = query.filter(Template.workspace_id == workspace_id)
    else:
        # Show public templates and user's workspace templates
        query = query.filter(
            or_(
                Template.workspace_id == current_user.workspace_id,
                Template.featured == True  # Public featured templates
            )
        )
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * per_page
    templates = query.offset(offset).limit(per_page).all()
    
    total_pages = (total + per_page - 1) // per_page
    
    return TemplateSearchResponse(
        templates=templates,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.post("/", response_model=TemplateSchema)
async def create_template(
    template_data: TemplateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new template"""
    if not current_user.workspace_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User must belong to a workspace to create templates"
        )
    
    template = Template(
        title=template_data.title,
        description=template_data.description,
        image=str(template_data.image) if template_data.image else None,
        category=template_data.category,
        tags=template_data.tags,
        version=template_data.version,
        author_id=current_user.id,
        workspace_id=current_user.workspace_id,
        agent_config=template_data.agent_config.dict(),
        ui_inputs=[ui_input.dict() for ui_input in template_data.ui_inputs],
        runtime_settings=template_data.runtime_settings.dict()
    )
    
    db.add(template)
    db.commit()
    db.refresh(template)
    
    return template


@router.get("/search", response_model=TemplateSearchResponse)
async def search_templates(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Search templates by title, description, or tags"""
    search_term = f"%{q}%"
    
    query = db.query(Template).filter(
        or_(
            Template.title.ilike(search_term),
            Template.description.ilike(search_term),
            func.array_to_string(Template.tags, ',').ilike(search_term)
        )
    ).filter(
        or_(
            Template.workspace_id == current_user.workspace_id,
            Template.featured == True
        )
    )
    
    total = query.count()
    offset = (page - 1) * per_page
    templates = query.offset(offset).limit(per_page).all()
    
    total_pages = (total + per_page - 1) // per_page
    
    return TemplateSearchResponse(
        templates=templates,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.get("/categories", response_model=TemplateCategoriesResponse)
async def get_template_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all available template categories"""
    categories = db.query(Template.category).distinct().all()
    category_list = [cat[0] for cat in categories if cat[0]]
    
    return TemplateCategoriesResponse(categories=sorted(category_list))


@router.get("/{template_id}", response_model=TemplateWithAuthor)
async def get_template(
    template_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get template by ID"""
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
    
    return template


@router.put("/{template_id}", response_model=TemplateSchema)
async def update_template(
    template_id: UUID,
    template_data: TemplateUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update template"""
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    # Check if user can edit this template
    if template.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only template author can edit template"
        )
    
    # Update fields
    update_data = template_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field in ["agent_config", "ui_inputs", "runtime_settings"] and value is not None:
            if field == "agent_config":
                setattr(template, field, value.dict())
            elif field == "ui_inputs":
                setattr(template, field, [ui_input.dict() for ui_input in value])
            elif field == "runtime_settings":
                setattr(template, field, value.dict())
        elif value is not None:
            setattr(template, field, value)
    
    db.commit()
    db.refresh(template)
    
    return template


@router.delete("/{template_id}")
async def delete_template(
    template_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete template"""
    template = db.query(Template).filter(Template.id == template_id).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    # Check if user can delete this template
    if template.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only template author can delete template"
        )
    
    db.delete(template)
    db.commit()
    
    return {"message": "Template deleted successfully"}


@router.post("/{template_id}/clone", response_model=TemplateSchema)
async def clone_template(
    template_id: UUID,
    clone_data: TemplateCloneRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Clone a template"""
    original_template = db.query(Template).filter(Template.id == template_id).first()
    
    if not original_template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template not found"
        )
    
    # Check access permissions
    if (original_template.workspace_id != current_user.workspace_id and 
        not original_template.featured and 
        original_template.author_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Determine target workspace
    target_workspace_id = clone_data.workspace_id or current_user.workspace_id
    if not target_workspace_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target workspace required"
        )
    
    # Create cloned template
    cloned_template = Template(
        title=clone_data.title or f"{original_template.title} (Copy)",
        description=original_template.description,
        image=original_template.image,
        category=original_template.category,
        tags=original_template.tags,
        version="1.0.0",  # Reset version for cloned template
        author_id=current_user.id,
        workspace_id=target_workspace_id,
        agent_config=original_template.agent_config,
        ui_inputs=original_template.ui_inputs,
        runtime_settings=original_template.runtime_settings
    )
    
    db.add(cloned_template)
    db.commit()
    db.refresh(cloned_template)
    
    return cloned_template