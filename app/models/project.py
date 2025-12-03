from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database import Base


class Project(Base):
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), unique=True, nullable=False)
    description = Column(String(500), nullable=True)
    max_hours = Column(Float, nullable=True)  # Maximum hours budget (optional)
    max_budget = Column(Float, nullable=True)  # Maximum money budget (optional)
    end_date = Column(Date, nullable=True)  # End date (optional)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    assignments = relationship("ProjectAssignment", back_populates="project", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="project")


class ProjectAssignment(Base):
    """Assigns employees to projects with their hourly rate"""
    __tablename__ = "project_assignments"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    hourly_rate = Column(Float, nullable=False)  # Hourly value per employee per project
    is_active = Column(Boolean, default=True)
    assigned_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="project_assignments")
    project = relationship("Project", back_populates="assignments")
