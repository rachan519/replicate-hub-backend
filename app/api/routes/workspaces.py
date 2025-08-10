from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from slugify import slugify

from app.db.base import get_db
from app.db.models import User, Workspace
from app.schemas.workspace import (
    WorkspaceCreate, WorkspaceUpdate, Workspace as WorkspaceSchema,
    WorkspaceWithMembers
)
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/", response_model=List[WorkspaceSchema])
async def get_workspaces(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get all workspaces for current user"""
    # Get workspaces where user is owner or member
    workspaces = db.query(Workspace).filter(
        (Workspace.owner_id == current_user.id) |
        (Workspace.id == current_user.workspace_id)
    ).all()
    
    return workspaces


@router.post("/", response_model=WorkspaceSchema)
async def create_workspace(
    workspace_data: WorkspaceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new workspace"""
    # Generate slug if not provided
    if not hasattr(workspace_data, 'slug') or not workspace_data.slug:
        workspace_data.slug = slugify.slugify(workspace_data.name)
    
    # Check if slug already exists
    existing_workspace = db.query(Workspace).filter(Workspace.slug == workspace_data.slug).first()
    if existing_workspace:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workspace slug already exists"
        )
    
    workspace = Workspace(
        name=workspace_data.name,
        slug=workspace_data.slug,
        owner_id=current_user.id
    )
    
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    
    return workspace


@router.get("/{workspace_id}", response_model=WorkspaceWithMembers)
async def get_workspace(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get workspace by ID"""
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Check if user has access to this workspace
    if workspace.owner_id != current_user.id and current_user.workspace_id != workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    return workspace


@router.put("/{workspace_id}", response_model=WorkspaceSchema)
async def update_workspace(
    workspace_id: UUID,
    workspace_data: WorkspaceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update workspace"""
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Check if user is owner
    if workspace.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can update workspace"
        )
    
    # Update fields
    update_data = workspace_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field == "slug" and value:
            # Check if new slug already exists
            existing_workspace = db.query(Workspace).filter(
                Workspace.slug == value,
                Workspace.id != workspace_id
            ).first()
            if existing_workspace:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Workspace slug already exists"
                )
        setattr(workspace, field, value)
    
    db.commit()
    db.refresh(workspace)
    
    return workspace


@router.delete("/{workspace_id}")
async def delete_workspace(
    workspace_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete workspace"""
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Check if user is owner
    if workspace.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can delete workspace"
        )
    
    # Remove workspace reference from users
    db.query(User).filter(User.workspace_id == workspace_id).update({"workspace_id": None})
    
    db.delete(workspace)
    db.commit()
    
    return {"message": "Workspace deleted successfully"}


@router.post("/{workspace_id}/members")
async def add_workspace_member(
    workspace_id: UUID,
    member_email: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Add member to workspace"""
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Check if user is owner
    if workspace.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can add members"
        )
    
    # Find user to add
    user_to_add = db.query(User).filter(User.email == member_email).first()
    if not user_to_add:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Add user to workspace
    user_to_add.workspace_id = workspace_id
    db.commit()
    
    return {"message": "Member added successfully"}