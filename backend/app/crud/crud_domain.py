import uuid
from decimal import Decimal
from typing import Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.domain import Invoice, InvoiceStatus, Payment
from app.schemas.domain import InvoiceCreate, InvoiceUpdate, PaymentCreate


class CRUDInvoice:
    async def get_by_id(
        self, db: AsyncSession, *, vendor_id: uuid.UUID, invoice_id: uuid.UUID
    ) -> Invoice | None:
        """Fetch a single invoice scoped strictly to the active vendor tenant."""
        stmt = (
            select(Invoice)
            .options(selectinload(Invoice.payments))
            .where(Invoice.id == invoice_id, Invoice.vendor_id == vendor_id)
        )
        result = await db.execute(stmt)
        return result.scalars().first()

    async def get_multi(
        self,
        db: AsyncSession,
        *,
        vendor_id: uuid.UUID,
        skip: int = 0,
        limit: int = 100,
        status: InvoiceStatus | None = None,
    ) -> Sequence[Invoice]:
        """List invoices for the active vendor tenant with optional status filtering."""
        stmt = (
            select(Invoice)
            .options(selectinload(Invoice.payments))
            .where(Invoice.vendor_id == vendor_id)
        )
        if status:
            stmt = stmt.where(Invoice.status == status)
        
        stmt = stmt.offset(skip).limit(limit).order_by(Invoice.created_at.desc())
        result = await db.execute(stmt)
        return result.scalars().all()

    async def create(
        self, db: AsyncSession, *, vendor_id: uuid.UUID, obj_in: InvoiceCreate
    ) -> Invoice:
        """Create an invoice calculation for total amount."""
        total_amount = obj_in.subtotal + obj_in.tax_amount
        
        db_obj = Invoice(
            vendor_id=vendor_id,
            branch_id=obj_in.branch_id,
            invoice_number=obj_in.invoice_number,
            customer_name=obj_in.customer_name,
            customer_email=obj_in.customer_email,
            issue_date=obj_in.issue_date,
            due_date=obj_in.due_date,
            subtotal=obj_in.subtotal,
            tax_amount=obj_in.tax_amount,
            total_amount=total_amount,
            paid_amount=Decimal("0.00"),
            status=InvoiceStatus.DRAFT,
        )
        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj

    async def update(
        self,
        db: AsyncSession,
        *,
        db_obj: Invoice,
        obj_in: InvoiceUpdate | dict,
    ) -> Invoice:
        """Update invoice details and recalculate totals if modified."""
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        # Recalculate total if monetary values changed
        if "subtotal" in update_data or "tax_amount" in update_data:
            db_obj.total_amount = db_obj.subtotal + db_obj.tax_amount

        db.add(db_obj)
        await db.commit()
        await db.refresh(db_obj)
        return db_obj


class CRUDPayment:
    async def get_by_id(
        self, db: AsyncSession, *, vendor_id: uuid.UUID, payment_id: uuid.UUID
    ) -> Payment | None:
        """Fetch a payment scoped strictly to the tenant."""
        stmt = select(Payment).where(
            Payment.id == payment_id, Payment.vendor_id == vendor_id
        )
        result = await db.execute(stmt)
        return result.scalars().first()

    async def get_by_invoice(
        self, db: AsyncSession, *, vendor_id: uuid.UUID, invoice_id: uuid.UUID
    ) -> Sequence[Payment]:
        """Fetch all payments for a specific invoice under the tenant."""
        stmt = (
            select(Payment)
            .where(Payment.invoice_id == invoice_id, Payment.vendor_id == vendor_id)
            .order_by(Payment.payment_date.desc())
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    async def create(
        self,
        db: AsyncSession,
        *,
        vendor_id: uuid.UUID,
        invoice: Invoice,
        obj_in: PaymentCreate,
    ) -> Payment:
        """
        Record a new payment and update the parent invoice status atomically.
        """
        db_payment = Payment(
            vendor_id=vendor_id,
            invoice_id=invoice.id,
            amount=obj_in.amount,
            payment_method=obj_in.payment_method,
            reference_code=obj_in.reference_code,
        )
        db.add(db_payment)

        # Update parent invoice paid_amount and status
        invoice.paid_amount += obj_in.amount
        if invoice.paid_amount >= invoice.total_amount:
            invoice.status = InvoiceStatus.PAID
        elif invoice.paid_amount > Decimal("0.00"):
            invoice.status = InvoiceStatus.PARTIALLY_PAID

        db.add(invoice)
        await db.commit()
        await db.refresh(db_payment)
        await db.refresh(invoice)
        return db_payment


invoice = CRUDInvoice()
payment = CRUDPayment()