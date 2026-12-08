"""Book issue, return, and loan-history routes."""

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.database import templates
from app.library import (
    active_loans,
    active_reservations,
    available_books,
    available_copy_counts,
    is_overdue,
    loaned_copy_counts,
    promote_waiting_reservations,
)
from app.models import Book, BookLoan, Reservation, Student

router = APIRouter(prefix="/loans", tags=["loans"])


@router.get("", response_class=HTMLResponse, name="loan_list")
@router.get("/", include_in_schema=False)
def loan_list(request: Request):
    """Show current checkouts and returned-loan history."""
    books_by_id = {book.id: book for book in Book.all()}
    students_by_id = {student.id: student for student in Student.all()}
    loans = sorted(
        BookLoan.all(),
        key=lambda loan: (loan.returned_on is not None, loan.due_on),
    )
    loan_rows = [
        {
            "loan": loan,
            "book_id": loan.book_id if loan.book_id in books_by_id else None,
            "book_title": (
                books_by_id[loan.book_id].title
                if loan.book_id in books_by_id
                else f"Removed book #{loan.book_id}"
            ),
            "member_name": (
                students_by_id[loan.student_id].name
                if loan.student_id in students_by_id
                else f"Removed member #{loan.student_id}"
            ),
            "overdue": is_overdue(loan),
        }
        for loan in loans
    ]
    return templates.TemplateResponse(
        "loan_list.html",
        {"request": request, "loans": loan_rows},
    )


@router.get("/new", response_class=HTMLResponse, name="loan_new")
def loan_new(
    request: Request,
    book_id: Optional[int] = Query(default=None),
    reservation_id: Optional[int] = Query(default=None),
):
    """Show the form to issue an available book to an active member."""
    reservation = None
    reserved_member = None
    books = available_books()
    members = Student.filter(is_active=True).all()
    if reservation_id is not None:
        reservation = Reservation.filter(id=reservation_id).first()
        if reservation is None:
            raise HTTPException(status_code=404, detail="Reservation not found.")
        if reservation.status != "ready":
            raise HTTPException(status_code=409, detail="This reservation is not ready for pickup.")
        reserved_book = Book.filter(id=reservation.book_id).first()
        reserved_member = Student.filter(id=reservation.student_id).first()
        if reserved_book is None or reserved_member is None:
            raise HTTPException(status_code=409, detail="The reserved book or member no longer exists.")
        if not reserved_book.is_active or not reserved_member.is_active:
            raise HTTPException(status_code=409, detail="The reserved book or member is inactive.")
        if all(book.id != reserved_book.id for book in books):
            books.append(reserved_book)
        book_id = reserved_book.id
        members = [reserved_member]

    return templates.TemplateResponse(
        "loan_form.html",
        {
            "request": request,
            "books": books,
            "available_copies": available_copy_counts(),
            "members": members,
            "selected_book_id": book_id,
            "selected_member_id": reserved_member.id if reserved_member else None,
            "reserved_member": reserved_member,
            "reservation_id": reservation.id if reservation else None,
            "today": date.today().isoformat(),
            "due_date_default": (date.today() + timedelta(days=14)).isoformat(),
        },
    )


@router.post("", name="loan_create")
@router.post("/", include_in_schema=False)
def loan_create(
    book_id: int = Form(...),
    student_id: int = Form(...),
    due_on: str = Form(...),
    reservation_id: Optional[int] = Form(default=None),
):
    """Issue a book to a member with a staff-selected due date."""
    try:
        due_date = date.fromisoformat(due_on)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Enter a valid due date.") from exc

    today = date.today()
    if due_date < today:
        raise HTTPException(status_code=400, detail="The due date cannot be in the past.")

    book = Book.filter(id=book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found.")
    if not book.is_active:
        raise HTTPException(status_code=409, detail="This book is not available for checkout.")

    member = Student.filter(id=student_id).first()
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")
    if not member.is_active:
        raise HTTPException(status_code=409, detail="This member is inactive.")

    reservation = None
    if reservation_id is not None:
        reservation = Reservation.filter(id=reservation_id).first()
        if (
            reservation is None
            or reservation.status != "ready"
            or reservation.book_id != book_id
            or reservation.student_id != student_id
        ):
            raise HTTPException(
                status_code=409,
                detail="The ready reservation must match this book and member.",
            )
        if loaned_copy_counts().get(book_id, 0) >= book.total_copies:
            raise HTTPException(status_code=409, detail="No copies of this book are available.")
    else:
        if any(
            item.status == "ready"
            for item in active_reservations(book_id=book_id, student_id=student_id)
        ):
            raise HTTPException(
                status_code=409,
                detail="Use this member's ready reservation to check out the held copy.",
            )
        if available_copy_counts().get(book_id, 0) < 1:
            raise HTTPException(status_code=409, detail="No copies of this book are currently available.")

    BookLoan.create(
        book_id=book_id,
        student_id=student_id,
        issued_on=today.isoformat(),
        due_on=due_date.isoformat(),
    )
    if reservation is not None:
        reservation.status = "fulfilled"
        reservation.fulfilled_on = today.isoformat()
        reservation.save()
    promote_waiting_reservations(book_id)
    return RedirectResponse(url="/loans", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{loan_id}/return", name="loan_return")
def loan_return(loan_id: int):
    """Mark an active checkout as returned."""
    loan = BookLoan.filter(id=loan_id).first()
    if loan is None:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.returned_on is not None:
        raise HTTPException(status_code=409, detail="This book has already been returned.")

    loan.returned_on = date.today().isoformat()
    loan.save()
    promote_waiting_reservations(loan.book_id)
    return RedirectResponse(url="/loans", status_code=status.HTTP_303_SEE_OTHER)
