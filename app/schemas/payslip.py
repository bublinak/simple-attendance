from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime
from app.models.payslip import PayslipStatus


class PayslipItemBase(BaseModel):
    project_id: int
    hours: float
    hourly_rate: float
    amount: float


class PayslipItemCreate(PayslipItemBase):
    pass


class PayslipItem(PayslipItemBase):
    id: int
    payslip_id: int
    
    class Config:
        from_attributes = True


class PayslipItemWithDetails(PayslipItem):
    project_name: str


class PayslipBase(BaseModel):
    user_id: int
    period_start: date
    period_end: date
    notes: Optional[str] = None


class PayslipCreate(PayslipBase):
    pass


class PayslipUpdate(BaseModel):
    status: Optional[PayslipStatus] = None
    notes: Optional[str] = None


class Payslip(PayslipBase):
    id: int
    total_hours: float
    total_amount: float
    status: PayslipStatus
    created_by_user_id: int
    created_at: datetime
    updated_at: datetime
    items: List[PayslipItem] = []
    
    class Config:
        from_attributes = True


class PayslipWithDetails(Payslip):
    user_name: str
    created_by_name: str
    user_bank_account: Optional[str] = None
    user_bank_account_iban: Optional[str] = None  # IBAN format for payment QR codes
    items: List[PayslipItemWithDetails] = []
