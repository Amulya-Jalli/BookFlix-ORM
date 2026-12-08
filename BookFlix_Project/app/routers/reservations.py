"""Book reservation queue and in-app notification routes."""

from datetime import date

from fastapi import APIRouter, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.database import templates
from app.library import (
    active_reservations,
    available_copy_counts,
    promote_waiting_reservations,
)
from app.models import Book, Reservation, Student

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get("", response_class=HTMLResponse, name="reservation_list")
@router.get("/", include_in_schema=False)
def reservation_list(request: Request):
    """Show the FIFO reservation queue and in-app ready notifications."""
    books_by_id = {book.id: book for book in Book.all()}
    members_by_id = {member.id: member for member in Student.all()}
    waiting_positions = {}
    waiting_by_book = {}
    for reservation in sorted(
        Reservation.all(),
        key=lambda item: (item.reserved_on, item.id),
    ):
        if reservation.status == "waiting":
            waiting_by_book.setdefault(reservation.book_id, []).append(reservation)
    for waiting in waiting_by_book.values():
        for position, reservation in enumerate(waiting, start=1):
            waiting_positions[reservation.id] = position

    reservations = sorted(Reservation.all(), key=lambda item: item.id)
    reservation_rows = [
        {
            "reservation": reservation,
            "book_id": (
                reservation.book_id
                if reservation.book_id in books_by_id
                else None
            ),
            "book_title": (
                books_by_id[reservation.book_id].title
                if reservation.book_id in books_by_id
                else f"Removed book #{reservation.book_id}"
            ),
            "member_name": (
                members_by_id[reservation.student_id].name
                if reservation.student_id in members_by_id
                else f"Removed member #{reservation.student_id}"
            ),
            "queue_position": waiting_positions.get(reservation.id),
        }
        for reservation in reservations
    ]
    return templates.TemplateResponse(
        "reservation_list.html",
        {
            "request": request,
            "reservations": reservation_rows,
        },
    )


@router.get("/new", response_class=HTMLResponse, name="reservation_new")
def reservation_new(request: Request, book_id: int = Query(...)):
    """Show the form to reserve a currently unavailable book."""
    book = Book.filter(id=book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found.")
    if not book.is_active:
        raise HTTPException(status_code=409, detail="Inactive books cannot be reserved.")
    if available_copy_counts().get(book_id, 0) > 0:
        raise HTTPException(status_code=409, detail="Copies are available; issue the book instead.")

    return templates.TemplateResponse(
        "reservation_form.html",
        {
            "request": request,
            "book": book,
            "members": Student.filter(is_active=True).all(),
        },
    )


@router.post("", name="reservation_create")
@router.post("/", include_in_schema=False)
def reservation_create(
    book_id: int = Form(...),
    student_id: int = Form(...),
):
    """Add an active member to the end of an unavailable book's queue."""
    book = Book.filter(id=book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found.")
    if not book.is_active:
        raise HTTPException(status_code=409, detail="Inactive books cannot be reserved.")
    if available_copy_counts().get(book_id, 0) > 0:
        raise HTTPException(status_code=409, detail="Copies are available; issue the book instead.")

    member = Student.filter(id=student_id).first()
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found.")
    if not member.is_active:
        raise HTTPException(status_code=409, detail="Inactive members cannot reserve books.")
    if any(
        reservation.student_id == student_id
        for reservation in active_reservations(book_id=book_id)
    ):
        raise HTTPException(
            status_code=409,
            detail="This member already has an active reservation for this book.",
        )

    Reservation.create(
        book_id=book_id,
        student_id=student_id,
        reserved_on=date.today().isoformat(),
        status="waiting",
    )
    return RedirectResponse(
        url="/reservations",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/{reservation_id}/cancel", name="reservation_cancel")
def reservation_cancel(reservation_id: int):
    """Cancel a waiting or ready reservation and release any copy hold."""
    reservation = Reservation.filter(id=reservation_id).first()
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    if reservation.status not in {"waiting", "ready"}:
        raise HTTPException(status_code=409, detail="This reservation is already closed.")

    book_id = reservation.book_id
    reservation.status = "cancelled"
    reservation.cancelled_on = date.today().isoformat()
    reservation.save()
    promote_waiting_reservations(book_id)
    return RedirectResponse(
        url="/reservations",
        status_code=status.HTTP_303_SEE_OTHER,
    )
