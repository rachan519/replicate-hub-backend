from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.db.models import User, Workspace
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services.auth_service import AuthService
from app.api.deps import get_current_user
from app.config import get_settings
from slugify import slugify
from datetime import datetime

router = APIRouter()
settings = get_settings()


@router.post("/register", response_model=TokenResponse)
async def register(
    user_data: RegisterRequest,
    db: Session = Depends(get_db)
):
    """Register a new user"""
    try:
        # Create user first (without workspace)
        user = AuthService.create_user(
            db=db,
            name=user_data.name,
            email=user_data.email,
            password=user_data.password,
            workspace_id=None  # No workspace initially
        )
        
        # Create workspace if provided (after user exists)
        if user_data.workspace_name:
            workspace_slug = slugify(user_data.workspace_name)
            # Check if workspace slug already exists
            existing_workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
            if existing_workspace:
                workspace_slug = f"{workspace_slug}-{int(datetime.utcnow().timestamp())}"
            
            workspace = Workspace(
                name=user_data.workspace_name,
                slug=workspace_slug,
                owner_id=user.id  # Now we have the user ID
            )
            db.add(workspace)
            db.flush()  # Get the ID without committing
            
            # Update user with workspace_id
            user.workspace_id = workspace.id
            db.commit()
        
        # Create access token
        access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = AuthService.create_access_token(
            data={"sub": str(user.id), "email": user.email},
            expires_delta=access_token_expires
        )
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
            user=UserResponse.from_orm(user)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"Registration error: {str(e)}")  # Add logging for debugging
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user"
        )


@router.post("/login", response_model=TokenResponse)
async def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    """Authenticate user and return JWT token"""
    user = AuthService.authenticate_user(db, login_data.email, login_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = AuthService.create_access_token(
        data={"sub": str(user.id), "email": user.email},
        expires_delta=access_token_expires
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.from_orm(user)
    )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """Get current user information"""
    return UserResponse.from_orm(current_user)