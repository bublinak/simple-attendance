from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.user import UserRole


# Token schemas
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


# User schemas
class UserRoleAssignmentBase(BaseModel):
    role: UserRole


class UserRoleAssignmentCreate(UserRoleAssignmentBase):
    pass


class UserRoleAssignment(UserRoleAssignmentBase):
    id: int
    user_id: int
    assigned_at: datetime
    
    class Config:
        from_attributes = True


class UserBase(BaseModel):
    email: EmailStr
    username: str
    first_name: str
    last_name: str
    is_employee: bool = True


class UserCreate(UserBase):
    password: str
    roles: List[UserRole] = [UserRole.EMPLOYEE]


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    is_active: Optional[bool] = None
    is_employee: Optional[bool] = None
    default_project_id: Optional[int] = None
    language: Optional[str] = None
    bank_account: Optional[str] = None
    bank_account_iban: Optional[str] = None


class UserPasswordUpdate(BaseModel):
    current_password: str
    new_password: str


class User(UserBase):
    id: int
    is_active: bool
    default_project_id: Optional[int] = None
    language: Optional[str] = "cs"
    bank_account: Optional[str] = None
    bank_account_iban: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    roles: List[UserRoleAssignment] = []
    
    class Config:
        from_attributes = True


class UserWithRoles(User):
    role_names: List[str] = []
    
    @classmethod
    def from_user(cls, user: User):
        user_dict = user.__dict__.copy()
        user_dict['role_names'] = [r.role.value for r in user.roles]
        return cls(**user_dict)
