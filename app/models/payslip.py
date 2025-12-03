from sqlalchemy import Column, Integer, Float, Date, DateTime, ForeignKey, String, Text, Enum as SQLAlchemyEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base


class PayslipStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    APPROVED = "approved"
    PAID = "paid"


class Payslip(Base):
    """Payslip records created by accountants"""
    __tablename__ = "payslips"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    total_hours = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)
    status = Column(SQLAlchemyEnum(PayslipStatus), default=PayslipStatus.DRAFT)
    notes = Column(Text, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="payslips")
    created_by = relationship("User", foreign_keys=[created_by_user_id])
    items = relationship("PayslipItem", back_populates="payslip", cascade="all, delete-orphan")
    month_submission = relationship("MonthSubmission", back_populates="payslip", uselist=False)


class PayslipItem(Base):
    """Individual line items in a payslip (per project breakdown)"""
    __tablename__ = "payslip_items"
    
    id = Column(Integer, primary_key=True, index=True)
    payslip_id = Column(Integer, ForeignKey("payslips.id"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    hours = Column(Float, nullable=False)
    hourly_rate = Column(Float, nullable=False)
    amount = Column(Float, nullable=False)
    
    # Relationships
    payslip = relationship("Payslip", back_populates="items")
    project = relationship("Project")
