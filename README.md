# Simple Attendance System

A simple attendance tracking system built with FastAPI and SQLite (with MySQL/PostgreSQL support).

## Features

- **User Management**: Multiple user roles (Admin, Employee, Accountant, Coinmaster)
- **Multi-language Support**: Czech and English UI with per-user language preferences
- **Project Management**: Create projects with budgets, hourly limits, and end dates
- **Employee Assignment**: Assign employees to projects with individual hourly rates
- **Attendance Tracking**: Log hours worked on specific projects
- **Period Locking**: Accountants can lock attendance periods
- **Payslip Generation**: Automatically generate payslips from attendance records
- **Approval Workflow**: Multi-step payslip approval (Draft → Pending → Approved → Paid)
- **Payment QR Codes**: Generate SPAYD QR codes for easy bank payments (Czech standard)
- **Bank Account Management**: Users can store their bank account for payments
- **Print Support**: Print-friendly payslip views

## Roles

| Role | Permissions |
|------|-------------|
| **Admin** | Full system access - manage users, projects, assignments. Can also be an employee |
| **Employee** | Log attendance hours on assigned projects, view own records and payslips |
| **Accountant** | Lock attendance periods, create and manage payslips. Can also be an employee |
| **Coinmaster** | Mark payslips as paid, manage payment status |

## Quick Start

### 1. Clone and Setup

```bash
git clone <repository-url>
cd simple-attendance
```

### 2. Create Virtual Environment

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings
```

### 5. Run the Application

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

## API Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Database Configuration

The system supports three database backends:

### SQLite (Default)

```env
DB_TYPE=sqlite
SQLITE_DB_PATH=attendance.db
```

### MySQL

```env
DB_TYPE=mysql
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_user
DB_PASSWORD=your_password
DB_NAME=attendance
```

### PostgreSQL

```env
DB_TYPE=postgresql
DB_HOST=localhost
DB_PORT=5432
DB_USER=your_user
DB_PASSWORD=your_password
DB_NAME=attendance
```

## API Endpoints

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register new user |
| POST | `/auth/login` | Login and get token |
| GET | `/auth/me` | Get current user info |

### Users

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/users/` | List all users (Admin) |
| GET | `/users/{id}` | Get user by ID (Admin) |
| POST | `/users/` | Create new user (Admin) |
| PUT | `/users/{id}` | Update user (Admin) |
| DELETE | `/users/{id}` | Delete user (Admin) |
| POST | `/users/{id}/roles` | Add role to user (Admin) |
| DELETE | `/users/{id}/roles/{role}` | Remove role from user (Admin) |
| PUT | `/users/me/bank-account` | Update own bank account |
| PUT | `/users/me/language` | Update own language preference |

### Projects

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/projects/` | List projects |
| GET | `/projects/{id}` | Get project details |
| POST | `/projects/` | Create project (Admin) |
| PUT | `/projects/{id}` | Update project (Admin) |
| DELETE | `/projects/{id}` | Delete project (Admin) |
| GET | `/projects/{id}/stats` | Get project statistics |
| GET | `/projects/{id}/assignments` | List project assignments (Admin) |
| POST | `/projects/{id}/assignments` | Assign employee (Admin) |
| PUT | `/projects/assignments/{id}` | Update assignment (Admin) |
| DELETE | `/projects/assignments/{id}` | Remove assignment (Admin) |
| GET | `/projects/my/assignments` | Get my assignments |

### Attendance

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/attendance/` | List attendance records |
| GET | `/attendance/my` | Get my attendance records |
| GET | `/attendance/{id}` | Get record by ID |
| POST | `/attendance/` | Create attendance record |
| PUT | `/attendance/{id}` | Update record |
| DELETE | `/attendance/{id}` | Delete record |
| GET | `/attendance/locks/` | List attendance locks (Admin/Accountant) |
| POST | `/attendance/locks/` | Create attendance lock (Admin/Accountant) |
| DELETE | `/attendance/locks/{id}` | Remove lock (Admin) |
| GET | `/attendance/summary/{user_id}` | Get attendance summary |

### Payslips

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/payslips/` | List payslips (Admin/Accountant/Coinmaster) |
| GET | `/payslips/my` | Get my payslips |
| GET | `/payslips/{id}` | Get payslip details |
| POST | `/payslips/` | Create payslip (Admin/Accountant) |
| PUT | `/payslips/{id}` | Update payslip status |
| DELETE | `/payslips/{id}` | Delete draft payslip (Admin/Accountant) |
| POST | `/payslips/{id}/regenerate` | Regenerate payslip (Admin/Accountant) |

> **Note**: Only Admin or Coinmaster can mark payslips as paid or revert payment status.

## Example Workflow

1. **Initial Setup**
   - First user to register becomes Admin
   - Admin creates projects (e.g., "Programming", "Accounting", "HW Development")

2. **Employee Management**
   - Admin creates employee accounts
   - Admin assigns employees to projects with hourly rates

3. **Attendance Logging**
   - Employees log their daily hours on assigned projects
   - Include descriptions of work performed

4. **Period Closing**
   - At month end, Accountant locks the attendance period
   - Locked records cannot be modified

5. **Payslip Generation**
   - Accountant creates payslips for employees
   - Payslips automatically calculate totals from attendance records
   - Payslips progress through states: Draft → Pending → Approved → Paid

6. **Payment Processing**
   - Coinmaster reviews approved payslips
   - QR codes generated for easy bank transfers (SPAYD format)
   - Variable symbol is the employee's system ID
   - Coinmaster marks payslips as paid after payment

## User Profile

Each user has a profile with:
- **System ID**: Unique identifier used as variable symbol for payments
- **Bank Account**: IBAN format bank account for receiving payments
- **Language Preference**: Choose between Czech and English UI

## Project Structure

```
simple-attendance/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application
│   ├── config.py         # Configuration settings
│   ├── database.py       # Database connection
│   ├── auth.py           # Authentication logic
│   ├── i18n.py           # Internationalization (Czech/English)
│   ├── models/           # SQLAlchemy models
│   │   ├── user.py
│   │   ├── project.py
│   │   ├── attendance.py
│   │   └── payslip.py
│   ├── schemas/          # Pydantic schemas
│   │   ├── user.py
│   │   ├── project.py
│   │   ├── attendance.py
│   │   └── payslip.py
│   ├── routers/          # API routers
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── projects.py
│   │   ├── attendance.py
│   │   └── payslips.py
│   └── templates/        # HTML templates
│       ├── layout.html
│       ├── index.html
│       ├── profile.html
│       ├── payslips.html
│       ├── my_payslips.html
│       └── ...
├── requirements.txt
├── .env.example
└── README.md
```

## Security Notes

- Change `SECRET_KEY` in production
- Configure CORS appropriately for your deployment
- Use HTTPS in production
- Consider rate limiting for production deployments

## License

MIT License