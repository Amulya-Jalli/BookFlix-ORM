"""Fine balances and payment-history routes."""

from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.database import templates
from app.library import (
    FINE_RATE_PAISE_PER_DAY,
    calculate_fine_paise,
    format_inr,
)
from app.models import Book, BookLoan, FinePayment, Student

router = APIRouter(prefix="/fines", tags=["fines"])


@router.get("", response_class=HTMLResponse, name="fine_list")
def fine_list(request: Request):
    """Show outstanding fine balances and each fine's payment history."""
    books_by_id = {book.id: book for book in Book.all()}
    members_by_id = {member.id: member for member in Student.all()}
    payments_by_loan = {}
    for payment in FinePayment.all():
        payments_by_loan.setdefault(payment.loan_id, []).append(payment)

    fine_rows = []
    for loan in BookLoan.all():
        payments = sorted(
            payments_by_loan.get(loan.id, []),
            key=lambda payment: (payment.paid_on, payment.id),
            reverse=True,
        )
        payment_rows = [
            {
                "paid_on": payment.paid_on,
                "amount_display": format_inr(payment.amount_paise),
            }
            for payment in payments
        ]
        fine_paise = calculate_fine_paise(loan)
        paid_paise = sum(payment.amount_paise for payment in payments)
        pending_paise = max(fine_paise - paid_paise, 0)
        if fine_paise == 0 and not payments:
            continue

        fine_rows.append(
            {
                "loan": loan,
                "book_id": loan.book_id if loan.book_id in books_by_id else None,
                "book_title": (
                    books_by_id[loan.book_id].title
                    if loan.book_id in books_by_id
                    else f"Removed book #{loan.book_id}"
                ),
                "member_name": (
                    members_by_id[loan.student_id].name
                    if loan.student_id in members_by_id
                    else f"Removed member #{loan.student_id}"
                ),
                "fine_paise": fine_paise,
                "fine_display": format_inr(fine_paise),
                "paid_paise": paid_paise,
                "paid_display": format_inr(paid_paise),
                "pending_paise": pending_paise,
                "pending_display": format_inr(pending_paise),
                "payment_amount_default": (
                    f"{pending_paise // 100}.{pending_paise % 100:02d}"
                ),
                "payments": payment_rows,
            }
        )

    fine_rows.sort(
        key=lambda row: (row["pending_paise"] == 0, row["loan"].due_on)
    )
    return templates.TemplateResponse(
        "fine_list.html",
        {
            "request": request,
            "fine_rows": fine_rows,
            "total_pending_display": format_inr(
                sum(row["pending_paise"] for row in fine_rows)
            ),
            "total_paid_display": format_inr(
                sum(row["paid_paise"] for row in fine_rows)
            ),
            "daily_rate_display": format_inr(FINE_RATE_PAISE_PER_DAY),
        },
    )


@router.post("/{loan_id}/payments", name="fine_payment_create")
def fine_payment_create(loan_id: int, amount: str = Form(...)):
    """Record a full or partial payment against an outstanding fine."""
    try:
        payment_amount = Decimal(amount.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid payment amount.",
        ) from exc

    if not payment_amount.is_finite() or payment_amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Payment amount must be greater than zero.",
        )
    amount_in_paise = payment_amount * 100
    if amount_in_paise != amount_in_paise.to_integral_value():
        raise HTTPException(
            status_code=400,
            detail="Payment amount cannot include fractions of a paise.",
        )
    amount_paise = int(amount_in_paise)

    loan = BookLoan.filter(id=loan_id).first()
    if loan is None:
        raise HTTPException(status_code=404, detail="Loan not found.")

    fine_paise = calculate_fine_paise(loan)
    paid_paise = sum(
        payment.amount_paise
        for payment in FinePayment.filter(loan_id=loan_id).all()
    )
    pending_paise = max(fine_paise - paid_paise, 0)
    if pending_paise == 0:
        raise HTTPException(status_code=409, detail="There is no outstanding fine.")
    if amount_paise > pending_paise:
        raise HTTPException(
            status_code=409,
            detail=f"Payment exceeds the outstanding fine of {format_inr(pending_paise)}.",
        )

    FinePayment.create(
        loan_id=loan_id,
        amount_paise=amount_paise,
        paid_on=date.today().isoformat(),
    )
    return RedirectResponse(url="/fines", status_code=status.HTTP_303_SEE_OTHER)
