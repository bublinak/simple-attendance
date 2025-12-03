from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os

router = APIRouter(prefix="/gui", tags=["GUI"])

# Get the directory where this file is located (app/routers/gui.py)
# Go up to app/, then to templates/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Registration page"""
    return templates.TemplateResponse("register.html", {"request": request})


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    """Dashboard page"""
    return templates.TemplateResponse("dashboard.html", {"request": request, "active_page": "dashboard"})


@router.get("/attendance", response_class=HTMLResponse)
async def attendance_page(request: Request):
    """Attendance page"""
    return templates.TemplateResponse("attendance.html", {"request": request, "active_page": "attendance"})


@router.get("/projects", response_class=HTMLResponse)
async def projects_page(request: Request):
    """Projects page"""
    return templates.TemplateResponse("projects.html", {"request": request, "active_page": "projects"})


@router.get("/users", response_class=HTMLResponse)
async def users_page(request: Request):
    """Users management page (Admin only)"""
    return templates.TemplateResponse("users.html", {"request": request, "active_page": "users"})


@router.get("/payslips", response_class=HTMLResponse)
async def payslips_page(request: Request):
    """Payslips management page (Admin/Accountant)"""
    return templates.TemplateResponse("payslips.html", {"request": request, "active_page": "payslips"})


@router.get("/my-payslips", response_class=HTMLResponse)
async def my_payslips_page(request: Request):
    """My Payslips page (Employee)"""
    return templates.TemplateResponse("my_payslips.html", {"request": request, "active_page": "my-payslips"})


@router.get("/approvals", response_class=HTMLResponse)
async def approvals_page(request: Request):
    """Attendance approvals page (Admin/Accountant)"""
    return templates.TemplateResponse("locks.html", {"request": request, "active_page": "approvals"})


@router.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request):
    """User profile page"""
    return templates.TemplateResponse("profile.html", {"request": request, "active_page": "profile"})


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    """System settings page (Admin only)"""
    return templates.TemplateResponse("settings.html", {"request": request, "active_page": "settings"})
