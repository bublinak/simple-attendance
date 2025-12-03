from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime


class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    max_hours: Optional[float] = None
    max_budget: Optional[float] = None
    end_date: Optional[date] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    max_hours: Optional[float] = None
    max_budget: Optional[float] = None
    end_date: Optional[date] = None
    is_active: Optional[bool] = None


class Project(ProjectBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ProjectAssignmentBase(BaseModel):
    user_id: int
    project_id: int
    hourly_rate: float


class ProjectAssignmentCreate(ProjectAssignmentBase):
    pass


class ProjectAssignmentUpdate(BaseModel):
    hourly_rate: Optional[float] = None
    is_active: Optional[bool] = None


class ProjectAssignment(ProjectAssignmentBase):
    id: int
    is_active: bool
    assigned_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ProjectAssignmentWithDetails(ProjectAssignment):
    user_name: str
    project_name: str


class ProjectStats(BaseModel):
    project_id: int
    project_name: str
    total_hours_logged: float
    total_amount_spent: float
    hours_remaining: Optional[float] = None
    budget_remaining: Optional[float] = None
