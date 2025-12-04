from typing import List, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.auth import (
    get_current_active_user,
    require_admin_or_accountant,
    require_admin_or_coinmaster,
    has_role,
    has_any_role
)
from app.models.user import User, UserRole
from app.models.project import Project, ProjectAssignment
from app.models.attendance import AttendanceRecord
from app.models.payslip import Payslip, PayslipItem, PayslipStatus
from app.schemas.payslip import (
    Payslip as PayslipSchema,
    PayslipCreate,
    PayslipUpdate,
    PayslipWithDetails,
    PayslipItemWithDetails
)

router = APIRouter(prefix="/payslips", tags=["Payslips"])


@router.get("/", response_model=List[PayslipWithDetails])
async def list_payslips(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    user_id: Optional[int] = None,
    status_filter: Optional[PayslipStatus] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List payslips (employees see only their own, admins/accountants see all)"""
    query = db.query(Payslip)
    
    # Non-admin/accountant users can only see their own payslips
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT]):
        query = query.filter(Payslip.user_id == current_user.id)
    elif user_id:
        query = query.filter(Payslip.user_id == user_id)
    
    if status_filter:
        query = query.filter(Payslip.status == status_filter)
    
    payslips = query.order_by(Payslip.period_end.desc()).offset(skip).limit(limit).all()
    
    result = []
    for payslip in payslips:
        user = db.query(User).filter(User.id == payslip.user_id).first()
        created_by = db.query(User).filter(User.id == payslip.created_by_user_id).first()
        
        items_with_details = []
        for item in payslip.items:
            project = db.query(Project).filter(Project.id == item.project_id).first()
            items_with_details.append(PayslipItemWithDetails(
                id=item.id,
                payslip_id=item.payslip_id,
                project_id=item.project_id,
                hours=item.hours,
                hourly_rate=item.hourly_rate,
                amount=item.amount,
                project_name=project.name if project else "Unknown"
            ))
        
        result.append(PayslipWithDetails(
            id=payslip.id,
            user_id=payslip.user_id,
            period_start=payslip.period_start,
            period_end=payslip.period_end,
            total_hours=payslip.total_hours,
            total_amount=payslip.total_amount,
            status=payslip.status,
            notes=payslip.notes,
            created_by_user_id=payslip.created_by_user_id,
            created_at=payslip.created_at,
            updated_at=payslip.updated_at,
            items=items_with_details,
            user_name=user.full_name if user else "Unknown",
            created_by_name=created_by.full_name if created_by else "Unknown",
            user_bank_account=user.bank_account if user else None,
            user_bank_account_iban=user.bank_account_iban if user else None
        ))
    
    return result


@router.get("/my", response_model=List[PayslipWithDetails])
async def get_my_payslips(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's payslips"""
    payslips = db.query(Payslip).filter(
        Payslip.user_id == current_user.id
    ).order_by(Payslip.period_end.desc()).offset(skip).limit(limit).all()
    
    result = []
    for payslip in payslips:
        created_by = db.query(User).filter(User.id == payslip.created_by_user_id).first()
        
        items_with_details = []
        for item in payslip.items:
            project = db.query(Project).filter(Project.id == item.project_id).first()
            items_with_details.append(PayslipItemWithDetails(
                id=item.id,
                payslip_id=item.payslip_id,
                project_id=item.project_id,
                hours=item.hours,
                hourly_rate=item.hourly_rate,
                amount=item.amount,
                project_name=project.name if project else "Unknown"
            ))
        
        result.append(PayslipWithDetails(
            id=payslip.id,
            user_id=payslip.user_id,
            period_start=payslip.period_start,
            period_end=payslip.period_end,
            total_hours=payslip.total_hours,
            total_amount=payslip.total_amount,
            status=payslip.status,
            notes=payslip.notes,
            created_by_user_id=payslip.created_by_user_id,
            created_at=payslip.created_at,
            updated_at=payslip.updated_at,
            items=items_with_details,
            user_name=current_user.full_name,
            created_by_name=created_by.full_name if created_by else "Unknown",
            user_bank_account=current_user.bank_account,
            user_bank_account_iban=current_user.bank_account_iban
        ))
    
    return result


@router.get("/{payslip_id}", response_model=PayslipWithDetails)
async def get_payslip(
    payslip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get payslip by ID"""
    payslip = db.query(Payslip).filter(Payslip.id == payslip_id).first()
    if not payslip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payslip not found"
        )
    
    # Check access
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT]):
        if payslip.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this payslip"
            )
    
    user = db.query(User).filter(User.id == payslip.user_id).first()
    created_by = db.query(User).filter(User.id == payslip.created_by_user_id).first()
    
    items_with_details = []
    for item in payslip.items:
        project = db.query(Project).filter(Project.id == item.project_id).first()
        items_with_details.append(PayslipItemWithDetails(
            id=item.id,
            payslip_id=item.payslip_id,
            project_id=item.project_id,
            hours=item.hours,
            hourly_rate=item.hourly_rate,
            amount=item.amount,
            project_name=project.name if project else "Unknown"
        ))
    
    return PayslipWithDetails(
        id=payslip.id,
        user_id=payslip.user_id,
        period_start=payslip.period_start,
        period_end=payslip.period_end,
        total_hours=payslip.total_hours,
        total_amount=payslip.total_amount,
        status=payslip.status,
        notes=payslip.notes,
        created_by_user_id=payslip.created_by_user_id,
        created_at=payslip.created_at,
        updated_at=payslip.updated_at,
        items=items_with_details,
        user_name=user.full_name if user else "Unknown",
        created_by_name=created_by.full_name if created_by else "Unknown",
        user_bank_account=user.bank_account if user else None,
        user_bank_account_iban=user.bank_account_iban if user else None
    )


@router.post("/", response_model=PayslipSchema, status_code=status.HTTP_201_CREATED)
async def create_payslip(
    payslip_data: PayslipCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Create a payslip from attendance records (Admin/Accountant only)"""
    # Validate dates
    if payslip_data.period_start > payslip_data.period_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Period start must be before period end"
        )
    
    # Verify user exists
    user = db.query(User).filter(User.id == payslip_data.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check for existing payslip in overlapping period
    existing = db.query(Payslip).filter(
        Payslip.user_id == payslip_data.user_id,
        Payslip.period_start <= payslip_data.period_end,
        Payslip.period_end >= payslip_data.period_start
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A payslip already exists for this user in an overlapping period"
        )
    
    # Get attendance records for the period
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == payslip_data.user_id,
        AttendanceRecord.date >= payslip_data.period_start,
        AttendanceRecord.date <= payslip_data.period_end
    ).all()
    
    if not records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No attendance records found for this period"
        )
    
    # Calculate totals by project
    project_totals = {}
    for record in records:
        if record.project_id not in project_totals:
            # Get hourly rate from assignment
            assignment = db.query(ProjectAssignment).filter(
                ProjectAssignment.user_id == payslip_data.user_id,
                ProjectAssignment.project_id == record.project_id
            ).first()
            hourly_rate = assignment.hourly_rate if assignment else 0.0
            
            project_totals[record.project_id] = {
                "hours": 0.0,
                "hourly_rate": hourly_rate
            }
        project_totals[record.project_id]["hours"] += record.hours
    
    # Calculate total amount
    total_hours = sum(p["hours"] for p in project_totals.values())
    total_amount = sum(p["hours"] * p["hourly_rate"] for p in project_totals.values())
    
    # Create payslip
    db_payslip = Payslip(
        user_id=payslip_data.user_id,
        period_start=payslip_data.period_start,
        period_end=payslip_data.period_end,
        total_hours=total_hours,
        total_amount=total_amount,
        notes=payslip_data.notes,
        created_by_user_id=current_user.id
    )
    db.add(db_payslip)
    db.flush()
    
    # Create payslip items
    for project_id, totals in project_totals.items():
        item = PayslipItem(
            payslip_id=db_payslip.id,
            project_id=project_id,
            hours=totals["hours"],
            hourly_rate=totals["hourly_rate"],
            amount=totals["hours"] * totals["hourly_rate"]
        )
        db.add(item)
    
    db.commit()
    db.refresh(db_payslip)
    return db_payslip


@router.put("/{payslip_id}", response_model=PayslipSchema)
async def update_payslip(
    payslip_id: int,
    payslip_data: PayslipUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update payslip status or notes (Admin/Accountant, with Coinmaster for paid status)"""
    payslip = db.query(Payslip).filter(Payslip.id == payslip_id).first()
    if not payslip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payslip not found"
        )
    
    # Check basic permission - must be admin, accountant, or coinmaster
    if not has_any_role(current_user, [UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.COINMASTER]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to update payslips"
        )
    
    # Status transition validation
    if payslip_data.status:
        valid_transitions = {
            PayslipStatus.DRAFT: [PayslipStatus.PENDING],
            PayslipStatus.PENDING: [PayslipStatus.APPROVED, PayslipStatus.DRAFT],
            PayslipStatus.APPROVED: [PayslipStatus.PAID, PayslipStatus.PENDING],
            PayslipStatus.PAID: [PayslipStatus.APPROVED]  # Only admin/coinmaster can revert
        }
        
        if payslip_data.status not in valid_transitions.get(payslip.status, []):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot transition from {payslip.status.value} to {payslip_data.status.value}"
            )
        
        # Marking as paid or reverting from paid requires admin or coinmaster
        if payslip_data.status == PayslipStatus.PAID or payslip.status == PayslipStatus.PAID:
            if not has_any_role(current_user, [UserRole.ADMIN, UserRole.COINMASTER]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only Admin or Coinmaster can mark payslips as paid or revert paid status"
                )
    
    update_data = payslip_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(payslip, field, value)
    
    db.commit()
    db.refresh(payslip)
    return payslip


@router.delete("/{payslip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_payslip(
    payslip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Delete a payslip (only if in draft status)"""
    payslip = db.query(Payslip).filter(Payslip.id == payslip_id).first()
    if not payslip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payslip not found"
        )
    
    if payslip.status != PayslipStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only delete payslips in draft status"
        )
    
    db.delete(payslip)
    db.commit()
    return None


@router.post("/{payslip_id}/regenerate", response_model=PayslipSchema)
async def regenerate_payslip(
    payslip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin_or_accountant)
):
    """Regenerate payslip from current attendance records (only if in draft status)"""
    payslip = db.query(Payslip).filter(Payslip.id == payslip_id).first()
    if not payslip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payslip not found"
        )
    
    if payslip.status != PayslipStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only regenerate payslips in draft status"
        )
    
    # Delete existing items
    db.query(PayslipItem).filter(PayslipItem.payslip_id == payslip_id).delete()
    
    # Get attendance records for the period
    records = db.query(AttendanceRecord).filter(
        AttendanceRecord.user_id == payslip.user_id,
        AttendanceRecord.date >= payslip.period_start,
        AttendanceRecord.date <= payslip.period_end
    ).all()
    
    # Calculate totals by project
    project_totals = {}
    for record in records:
        if record.project_id not in project_totals:
            assignment = db.query(ProjectAssignment).filter(
                ProjectAssignment.user_id == payslip.user_id,
                ProjectAssignment.project_id == record.project_id
            ).first()
            hourly_rate = assignment.hourly_rate if assignment else 0.0
            
            project_totals[record.project_id] = {
                "hours": 0.0,
                "hourly_rate": hourly_rate
            }
        project_totals[record.project_id]["hours"] += record.hours
    
    # Update totals
    total_hours = sum(p["hours"] for p in project_totals.values())
    total_amount = sum(p["hours"] * p["hourly_rate"] for p in project_totals.values())
    
    payslip.total_hours = total_hours
    payslip.total_amount = total_amount
    
    # Create new items
    for project_id, totals in project_totals.items():
        item = PayslipItem(
            payslip_id=payslip.id,
            project_id=project_id,
            hours=totals["hours"],
            hourly_rate=totals["hourly_rate"],
            amount=totals["hours"] * totals["hourly_rate"]
        )
        db.add(item)
    
    db.commit()
    db.refresh(payslip)
    return payslip
