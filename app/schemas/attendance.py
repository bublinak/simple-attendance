from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime


class AttendanceRecordBase(BaseModel):
    project_id: int
    date: date
    hours: Optional[float] = None
    description: Optional[str] = None


class AttendanceRecordCreate(AttendanceRecordBase):
    hours: float  # Required for manual creation


class AttendanceRecordUpdate(BaseModel):
    hours: Optional[float] = None
    description: Optional[str] = None


class AttendanceRecord(BaseModel):
    id: int
    user_id: int
    project_id: int
    date: date
    hours: Optional[float] = None
    description: Optional[str] = None
    is_locked: bool
    record_type: str = "manual"
    clock_in: Optional[datetime] = None
    clock_out: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AttendanceRecordWithDetails(AttendanceRecord):
    user_name: str
    project_name: str


# Clock in/out schemas
class ClockInRequest(BaseModel):
    project_id: int
    description: Optional[str] = None


class ClockOutRequest(BaseModel):
    record_id: int
    description: Optional[str] = None


class ClockStatusResponse(BaseModel):
    is_clocked_in: bool
    can_clock: bool = True  # Whether user can clock in/out for today
    lock_reason: Optional[str] = None  # Reason why clocking is disabled
    active_record: Optional[AttendanceRecordWithDetails] = None
    today_records: List[AttendanceRecordWithDetails] = []


# Month Submission schemas
class MonthSubmissionBase(BaseModel):
    year: int
    month: int


class MonthSubmissionCreate(MonthSubmissionBase):
    pass


class MonthSubmissionUpdate(BaseModel):
    status: Optional[str] = None
    rejection_reason: Optional[str] = None


class MonthSubmission(MonthSubmissionBase):
    id: int
    user_id: int
    status: str
    submitted_at: Optional[datetime] = None
    approved_by_user_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    payslip_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class MonthSubmissionWithDetails(MonthSubmission):
    user_name: str
    approved_by_name: Optional[str] = None
    total_hours: float = 0.0
    records_count: int = 0


class MonthSubmissionStatus(BaseModel):
    """Response for employee checking their submission status"""
    year: int
    month: int
    status: str  # draft, submitted, approved, rejected
    can_edit: bool
    can_submit: bool
    total_hours: float
    records_count: int
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None


# Legacy lock schemas (kept for backward compatibility)
class AttendanceLockBase(BaseModel):
    period_start: date
    period_end: date
    reason: Optional[str] = None


class AttendanceLockCreate(AttendanceLockBase):
    pass


class AttendanceLock(AttendanceLockBase):
    id: int
    locked_by_user_id: int
    locked_at: datetime
    
    class Config:
        from_attributes = True


class AttendanceSummary(BaseModel):
    user_id: int
    user_name: str
    period_start: date
    period_end: date
    total_hours: float
    records_by_project: List[dict]
