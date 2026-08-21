import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.domain import InvoiceStatus, PaymentMethod


# --- PAYMENT SCHEMAS ---

class PaymentBase(BaseModel):
    amount: Decimal = Field(..., gt=0, decimal_places=2, description="Payment amount must be greater than 0")
    payment_method: PaymentMethod
    reference_code: Optional[str] = Field(None, max_length=100)


class PaymentCreate(PaymentBase):
    invoice_id: uuid.UUID


class PaymentResponse(PaymentBase):
    id: uuid.UUID
    vendor_id: uuid.UUID
    invoice_id: uuid.UUID
    payment_date: datetime

    model_config = ConfigDict(from_attributes=True)


# --- INVOICE SCHEMAS ---

class InvoiceBase(BaseModel):
    branch_id: uuid.UUID
    invoice_number: str = Field(..., min_length=1, max_length=100)
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_email: Optional[EmailStr] = None
    issue_date: date = Field(default_factory=date.today)
    due_date: date
    subtotal: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)


class InvoiceCreate(InvoiceBase):
    pass


class InvoiceUpdate(BaseModel):
    customer_name: Optional[str] = Field(None, min_length=1, max_length=255)
    customer_email: Optional[EmailStr] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    status: Optional[InvoiceStatus] = None
    subtotal: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    tax_amount: Optional[Decimal] = Field(None, ge=0, decimal_places=2)


class InvoiceResponse(InvoiceBase):
    id: uuid.UUID
    vendor_id: uuid.UUID
    status: InvoiceStatus
    total_amount: Decimal
    paid_amount: Decimal
    created_at: datetime
    updated_at: datetime
    payments: List[PaymentResponse] = []

    model_config = ConfigDict(from_attributes=True)