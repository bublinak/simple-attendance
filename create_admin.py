#!/usr/bin/env python3
"""
Script to create an admin user for the Simple Attendance system.
Usage: python create_admin.py
"""

import sys
import getpass
from sqlalchemy.orm import Session

# Add the project root to path
sys.path.insert(0, ".")

from app.database import engine, Base, SessionLocal
from app.models import User, UserRole, UserRoleAssignment
from app.auth import get_password_hash


def create_admin():
    """Create an admin user interactively."""
    print("=" * 50)
    print("  Simple Attendance - Create Admin User")
    print("=" * 50)
    print()
    
    # Create all tables if they don't exist
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    try:
        # Get user input
        username = input("Username: ").strip()
        if not username:
            print("Error: Username is required")
            return False
        
        # Check if username exists
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            print(f"Error: Username '{username}' already exists")
            return False
        
        email = input("Email: ").strip()
        if not email:
            print("Error: Email is required")
            return False
        
        # Check if email exists
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"Error: Email '{email}' already exists")
            return False
        
        first_name = input("First name: ").strip()
        if not first_name:
            print("Error: First name is required")
            return False
        
        last_name = input("Last name: ").strip()
        if not last_name:
            print("Error: Last name is required")
            return False
        
        # Get password securely
        password = getpass.getpass("Password: ")
        if len(password) < 6:
            print("Error: Password must be at least 6 characters")
            return False
        
        password_confirm = getpass.getpass("Confirm password: ")
        if password != password_confirm:
            print("Error: Passwords do not match")
            return False
        
        # Create the user
        user = User(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            hashed_password=get_password_hash(password),
            is_active=True,
            is_employee=True
        )
        db.add(user)
        db.flush()  # Get the user ID
        
        # Assign admin role
        admin_role = UserRoleAssignment(
            user_id=user.id,
            role=UserRole.ADMIN
        )
        db.add(admin_role)
        
        db.commit()
        
        print()
        print("=" * 50)
        print(f"  Admin user '{username}' created successfully!")
        print("=" * 50)
        print()
        print(f"You can now log in at: http://127.0.0.1:8000/gui/login")
        print()
        
        return True
        
    except Exception as e:
        db.rollback()
        print(f"Error creating admin: {e}")
        return False
    finally:
        db.close()


def create_admin_noninteractive(username: str, email: str, first_name: str, last_name: str, password: str):
    """Create an admin user non-interactively (for scripting)."""
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    try:
        # Check if username exists
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            print(f"Error: Username '{username}' already exists")
            return False
        
        # Check if email exists
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"Error: Email '{email}' already exists")
            return False
        
        # Create the user
        user = User(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
            hashed_password=get_password_hash(password),
            is_active=True,
            is_employee=True
        )
        db.add(user)
        db.flush()
        
        # Assign admin role
        admin_role = UserRoleAssignment(
            user_id=user.id,
            role=UserRole.ADMIN
        )
        db.add(admin_role)
        
        db.commit()
        print(f"Admin user '{username}' created successfully!")
        return True
        
    except Exception as e:
        db.rollback()
        print(f"Error creating admin: {e}")
        return False
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) == 6:
        # Non-interactive mode: python create_admin.py username email first_name last_name password
        success = create_admin_noninteractive(
            sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
        )
    else:
        # Interactive mode
        success = create_admin()
    
    sys.exit(0 if success else 1)
