from sqlalchemy import Column, Integer, String, Boolean, Enum as SQLAlchemyEnum, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    EMPLOYEE = "employee"
    ACCOUNTANT = "accountant"
    COINMASTER = "coinmaster"


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
    is_employee = Column(Boolean, default=True)  # Admins/Accountants can also be employees
    default_project_id = Column(Integer, nullable=True)  # Default project for quick clock in
    language = Column(String(10), default="cs")  # User's preferred language (cs, en)
    bank_account = Column(String(50), nullable=True)  # Bank account display format (e.g., 123456789/0800)
    bank_account_iban = Column(String(50), nullable=True)  # Bank account IBAN format for payments
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    roles = relationship("UserRoleAssignment", back_populates="user", cascade="all, delete-orphan")
    project_assignments = relationship("ProjectAssignment", back_populates="user", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="user", cascade="all, delete-orphan")
    payslips = relationship("Payslip", back_populates="user", foreign_keys="[Payslip.user_id]", cascade="all, delete-orphan")
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


class UserRoleAssignment(Base):
    """Many-to-many relationship for user roles (a user can have multiple roles)"""
    __tablename__ = "user_role_assignments"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    role = Column(SQLAlchemyEnum(UserRole), nullable=False)
    assigned_at = Column(DateTime, default=datetime.utcnow)
    
    # Foreign key defined separately to avoid circular imports
    from sqlalchemy import ForeignKey
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="roles")
