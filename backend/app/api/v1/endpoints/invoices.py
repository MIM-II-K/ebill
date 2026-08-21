import uuid
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.crud.crud_domain import invoice as crud_invoice, payment as crud_payment
from app.models.domain import InvoiceStatus
from app.models.user import User
from app.schemas.domain import (
    InvoiceCreate,
    InvoiceResponse,
    InvoiceUpdate,
    PaymentCreate,
    PaymentResponse,
)

router = APIRouter()


async def get_current_vendor_id(
    current_user: User = Depends(get_current_user),
) -> uuid.UUID:
    """
    Extracts vendor_id from the current user context to guarantee tenant isolation.
    """
    # Assuming user model contains vendor_id or is linked to a tenant
    if not getattr(current_user, "vendor_id", None):
        # Fallback to user ID or raise if strict tenant mapping is enforced
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Current user is not associated with an active vendor tenant.",
        )
    return current_user.vendor_id


@router.get(
    "/",
    response_model=List[InvoiceResponse],
    summary="List tenant invoices",
)
async def list_invoices(
    db: AsyncSession = Depends(get_db),
    vendor_id: uuid.UUID = Depends(get_current_vendor_id),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    invoice_status: Optional[InvoiceStatus] = Query(None, alias="status"),
) -> Any:
    """
    Retrieve all invoices belonging strictly to the authenticated vendor.
    """
    invoices = await crud_invoice.get_multi(
        db, vendor_id=vendor_id, skip=skip, limit=limit, status=invoice_status
    )
    return invoices


@router.post(
    "/",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new invoice",
)
async def create_invoice(
    invoice_in: InvoiceCreate,
    db: AsyncSession = Depends(get_db),
    vendor_id: uuid.UUID = Depends(get_current_vendor_id),
) -> Any:
    """
    Create a new invoice under the current vendor tenant.
    """
    new_invoice = await crud_invoice.create(
        db, vendor_id=vendor_id, obj_in=invoice_in
    )
    return new_invoice


@router.get(
    "/{invoice_id}",
    response_model=InvoiceResponse,
    summary="Get invoice by ID",
)
async def get_invoice(
    invoice_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    vendor_id: uuid.UUID = Depends(get_current_vendor_id),
) -> Any:
    """
    Get detailed information for a specific invoice.
    """
    invoice = await crud_invoice.get_by_id(
        db, vendor_id=vendor_id, invoice_id=invoice_id
    )
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )
    return invoice


@router.patch(
    "/{invoice_id}",
    response_model=InvoiceResponse,
    summary="Update an invoice",
)
async def update_invoice(
    invoice_id: uuid.UUID,
    invoice_in: InvoiceUpdate,
    db: AsyncSession = Depends(get_db),
    vendor_id: uuid.UUID = Depends(get_current_vendor_id),
) -> Any:
    """
    Update an existing invoice safely within the tenant scope.
    """
    invoice = await crud_invoice.get_by_id(
        db, vendor_id=vendor_id, invoice_id=invoice_id
    )
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    updated_invoice = await crud_invoice.update(
        db, db_obj=invoice, obj_in=invoice_in
    )
    return updated_invoice


@router.post(
    "/{invoice_id}/payments",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a payment against an invoice",
)
async def record_payment(
    invoice_id: uuid.UUID,
    payment_in: PaymentCreate,
    db: AsyncSession = Depends(get_db),
    vendor_id: uuid.UUID = Depends(get_current_vendor_id),
) -> Any:
    """
    Record a new payment for an invoice and update invoice paid status.
    """
    invoice = await crud_invoice.get_by_id(
        db, vendor_id=vendor_id, invoice_id=invoice_id
    )
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    if invoice.status == InvoiceStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot record payments for a cancelled invoice",
        )

    payment = await crud_payment.create(
        db, vendor_id=vendor_id, invoice=invoice, obj_in=payment_in
    )
    return payment