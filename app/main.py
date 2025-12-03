from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.database import init_db
from app.routers import auth, users, projects, attendance, payslips, gui
from app.routers import settings as settings_router

app_settings = get_settings()

app = FastAPI(
    title=app_settings.APP_NAME,
    version=app_settings.APP_VERSION,
    description="""
Simple Attendance System API

## Features

- **User Management**: Create and manage users with different roles (Admin, Employee, Accountant)
- **Project Management**: Create projects with budgets, hourly limits, and assign employees
- **Attendance Tracking**: Log hours worked on projects
- **Payslip Generation**: Generate payslips from attendance records

## Roles

- **Admin**: Full access to all features, can manage users, projects, and assignments
- **Employee**: Can log attendance hours on assigned projects
- **Accountant**: Can lock attendance periods and create payslips

Note: Admins and Accountants can also be employees and log their own hours.
    """,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(attendance.router)
app.include_router(payslips.router)
app.include_router(settings_router.router)
app.include_router(gui.router)


@app.on_event("startup")
async def startup():
    """Initialize database on startup"""
    init_db()


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint - redirects to GUI"""
    return RedirectResponse(url="/gui/login")


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}
