from sqlalchemy import Column, Integer, Float, Date, DateTime, ForeignKey, String, Boolean, Text, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base


class AttendanceType(str, enum.Enum):
    MANUAL = "manual"  # Manual hours entry
    CLOCK = "clock"    # Clock in/out based


class SubmissionStatus(str, enum.Enum):
    DRAFT = "draft"        # Employee can still edit
    SUBMITTED = "submitted"  # Waiting for accountant approval
    APPROVED = "approved"    # Approved by accountant, payslip generated
    REJECTED = "rejected"    # Rejected, employee needs to fix and resubmit


class AttendanceRecord(Base):
    """Records employee hours worked on specific projects"""
    __tablename__ = "attendance_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    date = Column(Date, nullable=False)
    hours = Column(Float, nullable=True)  # Calculated from clock in/out or manually entered
    description = Column(Text, nullable=True)  # Description of work done
    is_locked = Column(Boolean, default=False)  # Locked by accountant after approval
    
    # Clock in/out support
    record_type = Column(String(20), default="manual")  # "manual" or "clock"
    clock_in = Column(DateTime, nullable=True)  # When user clocked in
    clock_out = Column(DateTime, nullable=True)  # When user clocked out
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="attendance_records")
    project = relationship("Project", back_populates="attendance_records")
    
    def calculate_hours(self):
        """Calculate hours from clock in/out times"""
        if self.clock_in and self.clock_out:
            delta = self.clock_out - self.clock_in
            return round(delta.total_seconds() / 3600, 2)
        return self.hours or 0.0


class MonthSubmission(Base):
    """Tracks monthly attendance submissions by employees for accountant approval"""
    __tablename__ = "month_submissions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)  # 1-12
    
    status = Column(String(20), default="draft")  # draft, submitted, approved, rejected
    
    # Submission tracking
    submitted_at = Column(DateTime, nullable=True)
    
    # Approval tracking
    approved_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    
    # Generated payslip reference
    payslip_id = Column(Integer, ForeignKey("payslips.id"), nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    approved_by = relationship("User", foreign_keys=[approved_by_user_id])
    payslip = relationship("Payslip", back_populates="month_submission")


class AttendanceLock(Base):
    """Tracks when attendance tables are locked by accountants - DEPRECATED, use MonthSubmission"""
    __tablename__ = "attendance_locks"
    
    id = Column(Integer, primary_key=True, index=True)
    locked_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    period_start = Column(Date, nullable=False)  # Start of locked period
    period_end = Column(Date, nullable=False)  # End of locked period
    locked_at = Column(DateTime, default=datetime.utcnow)
    reason = Column(String(500), nullable=True)
    
    # Relationships
    locked_by = relationship("User")
