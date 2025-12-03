# Database models
# Import all models to ensure relationships are registered
from app.models.user import User, UserRole, UserRoleAssignment
from app.models.project import Project, ProjectAssignment
from app.models.attendance import AttendanceRecord, AttendanceLock
from app.models.payslip import Payslip, PayslipItem, PayslipStatus
from app.models.settings import SystemSettings

__all__ = [
    "User", "UserRole", "UserRoleAssignment",
    "Project", "ProjectAssignment",
    "AttendanceRecord", "AttendanceLock",
    "Payslip", "PayslipItem", "PayslipStatus",
    "SystemSettings"
]