from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth import (
    authenticate_user,
    create_access_token,
    get_current_active_user,
    get_password_hash
)
from app.config import get_settings
from app.models.user import User, UserRole, UserRoleAssignment
from app.schemas.user import Token, UserCreate, User as UserSchema

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """Login and get access token"""
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/register", response_model=UserSchema, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user (creates first user as admin, subsequent as employees)"""
    # Check if user already exists
    existing_user = db.query(User).filter(
        (User.email == user_data.email) | (User.username == user_data.username)
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email or username already exists"
        )
    
    # Check if this is the first user (will be admin)
    is_first_user = db.query(User).count() == 0
    
    # Create user
    hashed_password = get_password_hash(user_data.password)
    db_user = User(
        email=user_data.email,
        username=user_data.username,
        hashed_password=hashed_password,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        is_employee=user_data.is_employee
    )
    db.add(db_user)
    db.flush()  # Get the user ID
    
    # Assign roles
    if is_first_user:
        # First user gets admin role
        role_assignment = UserRoleAssignment(user_id=db_user.id, role=UserRole.ADMIN)
        db.add(role_assignment)
        # Also add employee role if is_employee is true
        if user_data.is_employee:
            employee_role = UserRoleAssignment(user_id=db_user.id, role=UserRole.EMPLOYEE)
            db.add(employee_role)
    else:
        # Subsequent users get employee role by default
        for role in user_data.roles:
            role_assignment = UserRoleAssignment(user_id=db_user.id, role=role)
            db.add(role_assignment)
    
    db.commit()
    db.refresh(db_user)
    return db_user


@router.get("/me", response_model=UserSchema)
async def get_me(current_user: User = Depends(get_current_active_user)):
    """Get current user information"""
    return current_user
