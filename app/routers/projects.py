from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from app.database import get_db
from app.auth import (
    get_current_active_user,
    require_admin,
    has_role
)
from app.models.user import User, UserRole
from app.models.project import Project, ProjectAssignment
from app.models.attendance import AttendanceRecord
from app.schemas.project import (
    Project as ProjectSchema,
    ProjectCreate,
    ProjectUpdate,
    ProjectAssignment as ProjectAssignmentSchema,
    ProjectAssignmentCreate,
    ProjectAssignmentUpdate,
    ProjectAssignmentWithDetails,
    ProjectStats
)

router = APIRouter(prefix="/projects", tags=["Projects"])


# This route MUST be before /{project_id} routes to avoid path conflicts
@router.get("/my/assignments", response_model=List[ProjectAssignmentWithDetails])
async def get_my_assignments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's project assignments"""
    assignments = db.query(ProjectAssignment).options(
        joinedload(ProjectAssignment.project)
    ).filter(
        ProjectAssignment.user_id == current_user.id
    ).all()
    
    return [
        ProjectAssignmentWithDetails(
            id=assignment.id,
            user_id=assignment.user_id,
            project_id=assignment.project_id,
            hourly_rate=assignment.hourly_rate,
            is_active=assignment.is_active,
            assigned_at=assignment.assigned_at,
            updated_at=assignment.updated_at,
            user_name=current_user.full_name,
            project_name=assignment.project.name if assignment.project else "Unknown"
        )
        for assignment in assignments
    ]


@router.get("/", response_model=List[ProjectSchema])
async def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List all projects (employees see only their assigned projects)"""
    query = db.query(Project)
    
    # Non-admin users only see their assigned projects
    if not has_role(current_user, UserRole.ADMIN):
        assigned_project_ids = db.query(ProjectAssignment.project_id).filter(
            ProjectAssignment.user_id == current_user.id,
            ProjectAssignment.is_active == True
        ).subquery()
        query = query.filter(Project.id.in_(assigned_project_ids))
    
    if is_active is not None:
        query = query.filter(Project.is_active == is_active)
    
    projects = query.offset(skip).limit(limit).all()
    return projects


@router.get("/{project_id}", response_model=ProjectSchema)
async def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get project by ID"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check access for non-admin users
    if not has_role(current_user, UserRole.ADMIN):
        assignment = db.query(ProjectAssignment).filter(
            ProjectAssignment.project_id == project_id,
            ProjectAssignment.user_id == current_user.id,
            ProjectAssignment.is_active == True
        ).first()
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
    
    return project


@router.post("/", response_model=ProjectSchema, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Create a new project (Admin only)"""
    # Check for duplicate name
    existing = db.query(Project).filter(Project.name == project_data.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project with this name already exists"
        )
    
    db_project = Project(**project_data.model_dump())
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project


@router.put("/{project_id}", response_model=ProjectSchema)
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Update project (Admin only)"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check for duplicate name
    if project_data.name and project_data.name != project.name:
        existing = db.query(Project).filter(Project.name == project_data.name).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project with this name already exists"
            )
    
    update_data = project_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Delete a project (Admin only)"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check if project has attendance records
    has_records = db.query(AttendanceRecord).filter(
        AttendanceRecord.project_id == project_id
    ).first()
    if has_records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete project with attendance records. Deactivate it instead."
        )
    
    db.delete(project)
    db.commit()
    return None


@router.get("/{project_id}/stats", response_model=ProjectStats)
async def get_project_stats(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get project statistics"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Calculate total hours logged
    total_hours = db.query(func.sum(AttendanceRecord.hours)).filter(
        AttendanceRecord.project_id == project_id
    ).scalar() or 0.0
    
    # Get all attendance records with user_id for this project
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.project_id == project_id
    ).all()
    
    # Pre-fetch all assignments for this project in one query
    user_ids = list(set(r.user_id for r in records))
    assignments = db.query(ProjectAssignment).filter(
        ProjectAssignment.project_id == project_id,
        ProjectAssignment.user_id.in_(user_ids)
    ).all() if user_ids else []
    
    # Build assignment lookup map by user_id
    assignment_map = {a.user_id: a for a in assignments}
    
    # Calculate total amount spent
    total_amount = 0.0
    for record in records:
        assignment = assignment_map.get(record.user_id)
        if assignment and record.hours:
            total_amount += record.hours * assignment.hourly_rate
    
    return ProjectStats(
        project_id=project_id,
        project_name=project.name,
        total_hours_logged=total_hours,
        total_amount_spent=total_amount,
        hours_remaining=project.max_hours - total_hours if project.max_hours else None,
        budget_remaining=project.max_budget - total_amount if project.max_budget else None
    )


# Project Assignment endpoints
@router.get("/{project_id}/assignments", response_model=List[ProjectAssignmentWithDetails])
async def list_project_assignments(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """List all assignments for a project (Admin only)"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    assignments = db.query(ProjectAssignment).options(
        joinedload(ProjectAssignment.user)
    ).filter(
        ProjectAssignment.project_id == project_id
    ).all()
    
    return [
        ProjectAssignmentWithDetails(
            id=assignment.id,
            user_id=assignment.user_id,
            project_id=assignment.project_id,
            hourly_rate=assignment.hourly_rate,
            is_active=assignment.is_active,
            assigned_at=assignment.assigned_at,
            updated_at=assignment.updated_at,
            user_name=assignment.user.full_name if assignment.user else "Unknown",
            project_name=project.name
        )
        for assignment in assignments
    ]


@router.post("/{project_id}/assignments", response_model=ProjectAssignmentSchema, status_code=status.HTTP_201_CREATED)
async def create_project_assignment(
    project_id: int,
    assignment_data: ProjectAssignmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Assign an employee to a project (Admin only)"""
    # Verify project exists
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Verify user exists and is an employee
    user = db.query(User).filter(User.id == assignment_data.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    if not user.is_employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not an employee"
        )
    
    # Check for existing assignment
    existing = db.query(ProjectAssignment).filter(
        ProjectAssignment.user_id == assignment_data.user_id,
        ProjectAssignment.project_id == project_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already assigned to this project"
        )
    
    db_assignment = ProjectAssignment(
        user_id=assignment_data.user_id,
        project_id=project_id,
        hourly_rate=assignment_data.hourly_rate
    )
    db.add(db_assignment)
    db.commit()
    db.refresh(db_assignment)
    return db_assignment


@router.put("/assignments/{assignment_id}", response_model=ProjectAssignmentSchema)
async def update_project_assignment(
    assignment_id: int,
    assignment_data: ProjectAssignmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Update a project assignment (Admin only)"""
    assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.id == assignment_id
    ).first()
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )
    
    update_data = assignment_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(assignment, field, value)
    
    db.commit()
    db.refresh(assignment)
    return assignment


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Remove an employee from a project (Admin only)"""
    assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.id == assignment_id
    ).first()
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assignment not found"
        )
    
    db.delete(assignment)
    db.commit()
    return None
