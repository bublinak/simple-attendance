from typing import List, Optional
from datetime import date, datetime
from calendar import monthrange
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_

from app.database import get_db
from app.auth import (
    get_current_active_user,
    require_admin,
    require_admin_or_accountant,
    has_role,
    has_any_role
)
from app.models.user import User, UserRole
from app.models.project import Project, ProjectAssignment
from app.models.attendance import AttendanceRecord, AttendanceLock, MonthSubmission
from app.models.payslip import Payslip, PayslipItem
from app.schemas.attendance import (
    AttendanceRecord as AttendanceRecordSchema,
    AttendanceRecordCreate,
    AttendanceRecordUpdate,
    AttendanceRecordWithDetails,
    AttendanceLock as AttendanceLockSchema,
    AttendanceLockCreate,
    AttendanceSummary,
    ClockInRequest,
    ClockOutRequest,
    ClockStatusResponse,
    MonthSubmission as MonthSubmissionSchema,
    MonthSubmissionWithDetails,
    MonthSubmissionStatus
)

router = APIRouter(prefix="/attendance", tags=["Attendance"])


def is_period_locked(db: Session, target_date: date) -> bool:
    """Check if a specific date falls within a locked period (legacy)"""
    lock = db.query(AttendanceLock).filter(
        AttendanceLock.period_start <= target_date,
        AttendanceLock.period_end >= target_date
    ).first()
    return lock is not None


def is_month_locked_for_user(db: Session, user_id: int, target_date: date) -> bool:
    """Check if a month is locked for a user (submitted or approved)"""
    submission = db.query(MonthSubmission).filter(
        MonthSubmission.user_id == user_id,
        MonthSubmission.year == target_date.year,
        MonthSubmission.month == target_date.month,
        MonthSubmission.status.in_(["submitted", "approved"])
    ).first()
    return submission is not None


def can_user_edit_date(db: Session, user_id: int, target_date: date) -> bool:
    """Check if user can edit records for a specific date"""
    # Check legacy locks
    if is_period_locked(db, target_date):
        return False
    # Check month submission status
    if is_month_locked_for_user(db, user_id, target_date):
        return False
    return True


def can_user_log_hours_to_project(db: Session, user_id: int, project_id: int) -> bool:
    """Check if a user is assigned to a project"""
    assignment = db.query(ProjectAssignment).filter(
        ProjectAssignment.user_id == user_id,
        ProjectAssignment.project_id == project_id,
        ProjectAssignment.is_active == True
    ).first()
    return assignment is not None


def record_to_details(record: AttendanceRecord, user_name: str = None, project_name: str = None) -> AttendanceRecordWithDetails:
    """Convert AttendanceRecord to AttendanceRecordWithDetails"""
    return AttendanceRecordWithDetails(
        id=record.id,
        user_id=record.user_id,
        project_id=record.project_id,
        date=record.date,
        hours=record.hours,
        description=record.description,
        is_locked=record.is_locked,
        record_type=record.record_type or "manual",
        clock_in=record.clock_in,
        clock_out=record.clock_out,
        created_at=record.created_at,
        updated_at=record.updated_at,
        user_name=user_name or (record.user.full_name if record.user else "Unknown"),
        project_name=project_name or (record.project.name if record.project else "Unknown")
    )


# Clock in/out endpoints - MUST be before /{record_id} routes
@router.get("/clock/status", response_model=ClockStatusResponse)
async def get_clock_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current clock status for the user"""
    today = date.today()
    
    # Check if user can clock for today
    can_clock = True
    lock_reason = None
    
    if is_period_locked(db, today):
        can_clock = False
        lock_reason = "Period is locked"
    elif is_month_locked_for_user(db, current_user.id, today):
        can_clock = False
        lock_reason = "Month is submitted or approved"
    
    # Find active clock-in (no clock-out yet)
    active_record = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.record_type == "clock",
        AttendanceRecord.clock_in != None,
        AttendanceRecord.clock_out == None
    ).first()
    
    # Get today's completed clock records
    today_records = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.date == today,
        AttendanceRecord.record_type == "clock",
        AttendanceRecord.clock_out != None
    ).order_by(AttendanceRecord.clock_in.desc()).all()
    
    return ClockStatusResponse(
        is_clocked_in=active_record is not None,
        can_clock=can_clock,
        lock_reason=lock_reason,
        active_record=record_to_details(active_record, current_user.full_name) if active_record else None,
        today_records=[record_to_details(r, current_user.full_name) for r in today_records]
    )


@router.post("/clock/in", response_model=AttendanceRecordWithDetails)
async def clock_in(
    request: ClockInRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Clock in to start tracking time"""
    # Check if user is an employee
    if not current_user.is_employee:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only employees can clock in"
        )
    
    # Check if user is assigned to the project
    if not can_user_log_hours_to_project(db, current_user.id, request.project_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this project"
        )
    
    # Check if already clocked in
    existing = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.record_type == "clock",
        AttendanceRecord.clock_in != None,
        AttendanceRecord.clock_out == None
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already clocked in. Please clock out first."
        )
    
    now = datetime.utcnow()
    today = now.date()
    
    # Check if the period is locked (legacy)
    if is_period_locked(db, today):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot clock in during a locked period"
        )
    
    # Check if month is submitted or approved
    if is_month_locked_for_user(db, current_user.id, today):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot clock in - month is submitted or approved"
        )
    
    # Get project for response
    project = db.query(Project).filter(Project.id == request.project_id).first()
    
    # Create clock-in record
    db_record = AttendanceRecord(
        user_id=current_user.id,
        project_id=request.project_id,
        date=today,
        record_type="clock",
        clock_in=now,
        description=request.description
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    
    return record_to_details(db_record, current_user.full_name, project.name if project else "Unknown")


@router.post("/clock/out", response_model=AttendanceRecordWithDetails)
async def clock_out(
    request: ClockOutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Clock out to stop tracking time"""
    record = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.id == request.record_id,
        AttendanceRecord.user_id == current_user.id
    ).first()
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clock-in record not found"
        )
    
    if record.clock_out is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already clocked out for this record"
        )
    
    now = datetime.utcnow()
    today = now.date()
    
    # Check if the period is locked (legacy)
    if is_period_locked(db, today):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot clock out during a locked period"
        )
    
    # Check if month is submitted or approved
    if is_month_locked_for_user(db, current_user.id, today):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot clock out - month is submitted or approved"
        )
    
    record.clock_out = now
    
    # Calculate hours worked
    if record.clock_in:
        delta = now - record.clock_in
        record.hours = round(delta.total_seconds() / 3600, 2)
    
    # Update description if provided
    if request.description:
        record.description = request.description
    
    db.commit()
    db.refresh(record)
    
    return record_to_details(record, current_user.full_name)


@router.get("/", response_model=List[AttendanceRecordWithDetails])
async def list_attendance_records(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    user_id: Optional[int] = None,
    project_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List attendance records (employees see only their own, admins/accountants see all)"""
    query = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.user),
        joinedload(AttendanceRecord.project)
    )
    
    # Non-admin/accountant users can only see their own records
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT]):
        query = query.filter(AttendanceRecord.user_id == current_user.id)
    elif user_id:
        query = query.filter(AttendanceRecord.user_id == user_id)
    
    if project_id:
        query = query.filter(AttendanceRecord.project_id == project_id)
    if date_from:
        query = query.filter(AttendanceRecord.date >= date_from)
    if date_to:
        query = query.filter(AttendanceRecord.date <= date_to)
    
    records = query.order_by(AttendanceRecord.date.desc()).offset(skip).limit(limit).all()
    
    return [record_to_details(record) for record in records]


@router.get("/my", response_model=List[AttendanceRecordWithDetails])
async def get_my_attendance(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    project_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's attendance records"""
    query = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == current_user.id
    )
    
    if project_id:
        query = query.filter(AttendanceRecord.project_id == project_id)
    if date_from:
        query = query.filter(AttendanceRecord.date >= date_from)
    if date_to:
        query = query.filter(AttendanceRecord.date <= date_to)
    
    records = query.order_by(AttendanceRecord.date.desc()).offset(skip).limit(limit).all()
    
    return [record_to_details(record, current_user.full_name) for record in records]


@router.get("/{record_id}", response_model=AttendanceRecordWithDetails)
async def get_attendance_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get attendance record by ID"""
    record = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.user),
        joinedload(AttendanceRecord.project)
    ).filter(AttendanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attendance record not found"
        )
    
    # Check access
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT]):
        if record.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this record"
            )
    
    return record_to_details(record)


@router.post("/", response_model=AttendanceRecordSchema, status_code=status.HTTP_201_CREATED)
async def create_attendance_record(
    record_data: AttendanceRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new attendance record (employees log their own hours)"""
    # Check if user is an employee
    if not current_user.is_employee:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only employees can log attendance"
        )
    
    # Check if user is assigned to the project
    if not can_user_log_hours_to_project(db, current_user.id, record_data.project_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this project"
        )
    
    # Check if the month is locked (submitted or approved)
    if not can_user_edit_date(db, current_user.id, record_data.date):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot log hours for a submitted or locked period"
        )
    
    # Check for existing record on same date for same project (only for manual entries)
    existing = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.project_id == record_data.project_id,
        AttendanceRecord.date == record_data.date,
        AttendanceRecord.record_type == "manual"
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You already have an attendance record for this date and project. Update it instead."
        )
    
    # Validate hours
    if record_data.hours <= 0 or record_data.hours > 24:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hours must be between 0 and 24"
        )
    
    db_record = AttendanceRecord(
        user_id=current_user.id,
        project_id=record_data.project_id,
        date=record_data.date,
        hours=record_data.hours,
        description=record_data.description,
        record_type="manual"
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    return db_record


@router.put("/{record_id}", response_model=AttendanceRecordSchema)
async def update_attendance_record(
    record_id: int,
    record_data: AttendanceRecordUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update an attendance record"""
    record = db.query(AttendanceRecord).filter(AttendanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attendance record not found"
        )
    
    # Accountants can edit records for approval purposes
    is_accountant = has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT])
    
    # Check ownership (employees can only edit their own)
    if record.user_id != current_user.id and not is_accountant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update your own records"
        )
    
    # Check if record is locked (approved)
    if record.is_locked and not is_accountant:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update a locked record"
        )
    
    # Check if month is submitted (employees can't edit, but accountants can)
    if not is_accountant and not can_user_edit_date(db, record.user_id, record.date):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot update records in a submitted or locked period"
        )
    
    # Validate hours
    if record_data.hours is not None and (record_data.hours <= 0 or record_data.hours > 24):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hours must be between 0 and 24"
        )
    
    update_data = record_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(record, field, value)
    
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attendance_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete an attendance record"""
    record = db.query(AttendanceRecord).filter(AttendanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attendance record not found"
        )
    
    # Accountants can delete records during approval
    is_accountant = has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT])
    
    # Check ownership
    if record.user_id != current_user.id and not is_accountant:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own records"
        )
    
    # Check if record is locked
    if record.is_locked and not has_role(current_user, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete a locked record"
        )
    
    # Check if month is submitted (employees can't delete, but accountants can)
    if not is_accountant and not can_user_edit_date(db, record.user_id, record.date):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete records in a submitted or locked period"
        )
    
    db.delete(record)
    db.commit()
    return None


# ==================== MONTH SUBMISSION ENDPOINTS ====================

@router.get("/submissions/my/status", response_model=MonthSubmissionStatus)
async def get_my_month_status(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get the submission status for a specific month for the current user"""
    # Get or create submission record
    submission = db.query(MonthSubmission).filter(
        MonthSubmission.user_id == current_user.id,
        MonthSubmission.year == year,
        MonthSubmission.month == month
    ).first()
    
    # Calculate date range for the month
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    
    # Get records for this month
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.date >= first_day,
        AttendanceRecord.date <= last_day
    ).all()
    
    total_hours = sum(r.hours or 0 for r in records)
    records_count = len(records)
    
    status_str = submission.status if submission else "draft"
    can_edit = status_str in ["draft", "rejected"]
    can_submit = status_str in ["draft", "rejected"] and records_count > 0
    
    return MonthSubmissionStatus(
        year=year,
        month=month,
        status=status_str,
        can_edit=can_edit,
        can_submit=can_submit,
        total_hours=total_hours,
        records_count=records_count,
        submitted_at=submission.submitted_at if submission else None,
        approved_at=submission.approved_at if submission else None,
        rejection_reason=submission.rejection_reason if submission else None
    )


@router.post("/submissions/my/submit", response_model=MonthSubmissionSchema)
async def submit_month(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Submit a month for accountant approval"""
    if not current_user.is_employee:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only employees can submit months"
        )
    
    # Check if already submitted or approved
    existing = db.query(MonthSubmission).filter(
        MonthSubmission.user_id == current_user.id,
        MonthSubmission.year == year,
        MonthSubmission.month == month
    ).first()
    
    if existing and existing.status == "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This month is already approved"
        )
    
    if existing and existing.status == "submitted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This month is already submitted and awaiting approval"
        )
    
    # Calculate date range for the month
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    
    # Check there are records to submit
    records_count = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == current_user.id,
        AttendanceRecord.date >= first_day,
        AttendanceRecord.date <= last_day
    ).count()
    
    if records_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No attendance records to submit for this month"
        )
    
    now = datetime.utcnow()
    
    if existing:
        # Update existing (e.g., resubmit after rejection)
        existing.status = "submitted"
        existing.submitted_at = now
        existing.rejection_reason = None
        db.commit()
        db.refresh(existing)
        return existing
    else:
        # Create new submission
        submission = MonthSubmission(
            user_id=current_user.id,
            year=year,
            month=month,
            status="submitted",
            submitted_at=now
        )
        db.add(submission)
        db.commit()
        db.refresh(submission)
        return submission


# ==================== ACCOUNTANT SUBMISSION MANAGEMENT ====================

@router.get("/submissions/", response_model=List[MonthSubmissionWithDetails])
async def list_submissions(
    status_filter: Optional[str] = None,
    user_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """List all month submissions (Admin/Accountant only)"""
    query = db.query(MonthSubmission).options(
        joinedload(MonthSubmission.user),
        joinedload(MonthSubmission.approved_by)
    )
    
    if status_filter:
        query = query.filter(MonthSubmission.status == status_filter)
    if user_id:
        query = query.filter(MonthSubmission.user_id == user_id)
    
    submissions = query.order_by(
        MonthSubmission.year.desc(),
        MonthSubmission.month.desc(),
        MonthSubmission.submitted_at.desc()
    ).offset(skip).limit(limit).all()
    
    result = []
    for sub in submissions:
        # Calculate date range
        first_day = date(sub.year, sub.month, 1)
        last_day = date(sub.year, sub.month, monthrange(sub.year, sub.month)[1])
        
        # Get records stats
        records = db.query(AttendanceRecord).filter(
            AttendanceRecord.user_id == sub.user_id,
            AttendanceRecord.date >= first_day,
            AttendanceRecord.date <= last_day
        ).all()
        
        total_hours = sum(r.hours or 0 for r in records)
        
        result.append(MonthSubmissionWithDetails(
            id=sub.id,
            user_id=sub.user_id,
            year=sub.year,
            month=sub.month,
            status=sub.status,
            submitted_at=sub.submitted_at,
            approved_by_user_id=sub.approved_by_user_id,
            approved_at=sub.approved_at,
            rejection_reason=sub.rejection_reason,
            payslip_id=sub.payslip_id,
            created_at=sub.created_at,
            updated_at=sub.updated_at,
            user_name=sub.user.full_name if sub.user else "Unknown",
            approved_by_name=sub.approved_by.full_name if sub.approved_by else None,
            total_hours=total_hours,
            records_count=len(records)
        ))
    
    return result


@router.get("/submissions/{submission_id}/records", response_model=List[AttendanceRecordWithDetails])
async def get_submission_records(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Get all attendance records for a submission (for review)"""
    submission = db.query(MonthSubmission).filter(
        MonthSubmission.id == submission_id
    ).first()
    
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    
    # Calculate date range
    first_day = date(submission.year, submission.month, 1)
    last_day = date(submission.year, submission.month, monthrange(submission.year, submission.month)[1])
    
    records = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.user),
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == submission.user_id,
        AttendanceRecord.date >= first_day,
        AttendanceRecord.date <= last_day
    ).order_by(AttendanceRecord.date.desc()).all()
    
    return [record_to_details(r) for r in records]


@router.post("/submissions/{submission_id}/approve", response_model=MonthSubmissionWithDetails)
async def approve_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Approve a month submission and generate payslip"""
    submission = db.query(MonthSubmission).options(
        joinedload(MonthSubmission.user)
    ).filter(
        MonthSubmission.id == submission_id
    ).first()
    
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    
    if submission.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Can only approve submitted months. Current status: {submission.status}"
        )
    
    # Calculate date range
    first_day = date(submission.year, submission.month, 1)
    last_day = date(submission.year, submission.month, monthrange(submission.year, submission.month)[1])
    
    # Get all records for this month
    records = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == submission.user_id,
        AttendanceRecord.date >= first_day,
        AttendanceRecord.date <= last_day
    ).all()
    
    # Lock all records
    for record in records:
        record.is_locked = True
    
    # Calculate totals by project
    project_totals = {}
    for record in records:
        hours = record.hours or 0
        if record.project_id not in project_totals:
            # Get hourly rate from assignment
            assignment = db.query(ProjectAssignment).filter(
                ProjectAssignment.user_id == submission.user_id,
                ProjectAssignment.project_id == record.project_id
            ).first()
            rate = assignment.hourly_rate if assignment else 0
            project_totals[record.project_id] = {
                "project_id": record.project_id,
                "project_name": record.project.name if record.project else "Unknown",
                "hours": 0,
                "hourly_rate": rate
            }
        project_totals[record.project_id]["hours"] += hours
    
    total_hours = sum(p["hours"] for p in project_totals.values())
    total_amount = sum(p["hours"] * p["hourly_rate"] for p in project_totals.values())
    
    # Create payslip
    payslip = Payslip(
        user_id=submission.user_id,
        period_start=first_day,
        period_end=last_day,
        total_hours=total_hours,
        total_amount=total_amount,
        status="draft",
        created_by_user_id=current_user.id
    )
    db.add(payslip)
    db.flush()  # Get payslip ID
    
    # Create payslip items
    for project_id, data in project_totals.items():
        item = PayslipItem(
            payslip_id=payslip.id,
            project_id=project_id,
            hours=data["hours"],
            hourly_rate=data["hourly_rate"],
            amount=data["hours"] * data["hourly_rate"]
        )
        db.add(item)
    
    # Update submission
    now = datetime.utcnow()
    submission.status = "approved"
    submission.approved_by_user_id = current_user.id
    submission.approved_at = now
    submission.payslip_id = payslip.id
    
    db.commit()
    db.refresh(submission)
    
    return MonthSubmissionWithDetails(
        id=submission.id,
        user_id=submission.user_id,
        year=submission.year,
        month=submission.month,
        status=submission.status,
        submitted_at=submission.submitted_at,
        approved_by_user_id=submission.approved_by_user_id,
        approved_at=submission.approved_at,
        rejection_reason=submission.rejection_reason,
        payslip_id=submission.payslip_id,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
        user_name=submission.user.full_name if submission.user else "Unknown",
        approved_by_name=current_user.full_name,
        total_hours=total_hours,
        records_count=len(records)
    )


@router.post("/submissions/{submission_id}/reject", response_model=MonthSubmissionSchema)
async def reject_submission(
    submission_id: int,
    reason: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Reject a month submission - employee will need to fix and resubmit"""
    submission = db.query(MonthSubmission).filter(
        MonthSubmission.id == submission_id
    ).first()
    
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    
    if submission.status != "submitted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Can only reject submitted months. Current status: {submission.status}"
        )
    
    submission.status = "rejected"
    submission.rejection_reason = reason
    
    db.commit()
    db.refresh(submission)
    return submission


@router.post("/submissions/{submission_id}/reopen")
async def reopen_submission(
    submission_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Reopen an approved submission (Admin only) - unlocks records"""
    submission = db.query(MonthSubmission).filter(
        MonthSubmission.id == submission_id
    ).first()
    
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found"
        )
    
    if submission.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only reopen approved submissions"
        )
    
    # Calculate date range
    first_day = date(submission.year, submission.month, 1)
    last_day = date(submission.year, submission.month, monthrange(submission.year, submission.month)[1])
    
    # Unlock records
    db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == submission.user_id,
        AttendanceRecord.date >= first_day,
        AttendanceRecord.date <= last_day
    ).update({"is_locked": False})
    
    # Delete associated payslip if exists
    if submission.payslip_id:
        db.query(PayslipItem).filter(PayslipItem.payslip_id == submission.payslip_id).delete()
        db.query(Payslip).filter(Payslip.id == submission.payslip_id).delete()
    
    # Reset submission
    submission.status = "draft"
    submission.submitted_at = None
    submission.approved_by_user_id = None
    submission.approved_at = None
    submission.payslip_id = None
    
    db.commit()
    return {"message": "Submission reopened successfully"}


# ==================== LEGACY LOCK ENDPOINTS (kept for backward compatibility) ====================

@router.get("/locks/", response_model=List[AttendanceLockSchema])
async def list_attendance_locks(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """List all attendance locks (Admin/Accountant only) - LEGACY"""
    locks = db.query(AttendanceLock).order_by(
        AttendanceLock.period_end.desc()
    ).offset(skip).limit(limit).all()
    return locks


@router.post("/locks/", response_model=AttendanceLockSchema, status_code=status.HTTP_201_CREATED)
async def create_attendance_lock(
    lock_data: AttendanceLockCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Lock attendance records for a period (Admin/Accountant only)"""
    # Validate dates
    if lock_data.period_start > lock_data.period_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Period start must be before period end"
        )
    
    # Check for overlapping locks
    overlapping = db.query(AttendanceLock).filter(
        and_(
            AttendanceLock.period_start <= lock_data.period_end,
            AttendanceLock.period_end >= lock_data.period_start
        )
    ).first()
    if overlapping:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lock period overlaps with existing lock"
        )
    
    # Lock all records in the period
    db.query(AttendanceRecord).filter(
        AttendanceRecord.date >= lock_data.period_start,
        AttendanceRecord.date <= lock_data.period_end
    ).update({"is_locked": True})
    
    # Create lock record
    db_lock = AttendanceLock(
        locked_by_user_id=current_user.id,
        period_start=lock_data.period_start,
        period_end=lock_data.period_end,
        reason=lock_data.reason
    )
    db.add(db_lock)
    db.commit()
    db.refresh(db_lock)
    return db_lock


@router.delete("/locks/{lock_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attendance_lock(
    lock_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Remove an attendance lock (Admin only)"""
    lock = db.query(AttendanceLock).filter(AttendanceLock.id == lock_id).first()
    if not lock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lock not found"
        )
    
    # Unlock all records in the period
    db.query(AttendanceRecord).filter(
        AttendanceRecord.date >= lock.period_start,
        AttendanceRecord.date <= lock.period_end
    ).update({"is_locked": False})
    
    db.delete(lock)
    db.commit()
    return None


@router.get("/summary/{user_id}", response_model=AttendanceSummary)
async def get_attendance_summary(
    user_id: int,
    period_start: date,
    period_end: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get attendance summary for a user in a date range"""
    # Check access
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT]):
        if user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own summary"
            )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Get records with project eagerly loaded
    records = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.project)
    ).filter(
        AttendanceRecord.user_id == user_id,
        AttendanceRecord.date >= period_start,
        AttendanceRecord.date <= period_end
    ).all()
    
    # Pre-fetch all user's project assignments for the period in one query
    project_ids = list(set(r.project_id for r in records))
    assignments = db.query(ProjectAssignment).filter(
        ProjectAssignment.user_id == user_id,
        ProjectAssignment.project_id.in_(project_ids)
    ).all() if project_ids else []
    
    # Build assignment lookup map
    assignment_map = {a.project_id: a for a in assignments}
    
    project_summary = {}
    total_hours = 0.0
    
    for record in records:
        # Skip records without hours (e.g., ongoing clock-in)
        record_hours = record.hours or 0.0
        
        project_name = record.project.name if record.project else "Unknown"
        
        if record.project_id not in project_summary:
            assignment = assignment_map.get(record.project_id)
            hourly_rate = assignment.hourly_rate if assignment else 0.0
            
            project_summary[record.project_id] = {
                "project_id": record.project_id,
                "project_name": project_name,
                "hours": 0.0,
                "hourly_rate": hourly_rate,
                "amount": 0.0
            }
        
        project_summary[record.project_id]["hours"] += record_hours
        project_summary[record.project_id]["amount"] = (
            project_summary[record.project_id]["hours"] * 
            project_summary[record.project_id]["hourly_rate"]
        )
        total_hours += record_hours
    
    return AttendanceSummary(
        user_id=user_id,
        user_name=user.full_name,
        period_start=period_start,
        period_end=period_end,
        total_hours=total_hours,
        records_by_project=list(project_summary.values())
    )
