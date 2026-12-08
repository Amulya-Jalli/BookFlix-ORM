"""Shared book-loan and availability calculations."""

from datetime import date
from typing import Dict, List, Optional, Set

from app.models import Book, BookLoan, Reservation

FINE_RATE_PAISE_PER_DAY = 500


def active_loans() -> List[BookLoan]:
    """Return loan records for books that have not been returned."""
    return [loan for loan in BookLoan.all() if loan.returned_on is None]


def issued_book_ids() -> Set[int]:
    """Return book IDs currently checked out."""
    return {loan.book_id for loan in active_loans()}


def issued_student_ids() -> Set[int]:
    """Return member IDs with a book currently checked out."""
    return {loan.student_id for loan in active_loans()}


def loaned_copy_counts() -> Dict[int, int]:
    """Count active checkouts for each book title."""
    counts: Dict[int, int] = {}
    for loan in active_loans():
        counts[loan.book_id] = counts.get(loan.book_id, 0) + 1
    return counts


def active_reservations(
    book_id: Optional[int] = None,
    student_id: Optional[int] = None,
) -> List[Reservation]:
    """Return reservations that are waiting or holding a copy."""
    return [
        reservation
        for reservation in Reservation.all()
        if reservation.status in {"waiting", "ready"}
        and (book_id is None or reservation.book_id == book_id)
        and (student_id is None or reservation.student_id == student_id)
    ]


def ready_reservation_counts() -> Dict[int, int]:
    """Count copy holds belonging to members who were notified."""
    counts: Dict[int, int] = {}
    for reservation in Reservation.all():
        if reservation.status == "ready":
            counts[reservation.book_id] = counts.get(reservation.book_id, 0) + 1
    return counts


def active_reservation_book_ids() -> Set[int]:
    """Return book IDs with active reservations."""
    return {reservation.book_id for reservation in active_reservations()}


def available_copy_counts() -> Dict[int, int]:
    """Return unissued and unreserved copy counts for active books."""
    loaned_counts = loaned_copy_counts()
    reserved_counts = ready_reservation_counts()
    return {
        book.id: (
            max(
                book.total_copies
                - loaned_counts.get(book.id, 0)
                - reserved_counts.get(book.id, 0),
                0,
            )
            if book.is_active
            else 0
        )
        for book in Book.all()
    }


def available_books() -> List[Book]:
    """Return active catalog titles with at least one available copy."""
    copies_by_book = available_copy_counts()
    return [
        book
        for book in Book.filter(is_active=True).all()
        if copies_by_book.get(book.id, 0) > 0
    ]


def promote_waiting_reservations(book_id: int) -> None:
    """Mark FIFO reservations ready while available copies can be held."""
    book = Book.filter(id=book_id).first()
    if book is None or not book.is_active:
        return

    while available_copy_counts().get(book_id, 0) > 0:
        waiting = sorted(
            Reservation.filter(book_id=book_id, status="waiting").all(),
            key=lambda reservation: (reservation.reserved_on, reservation.id),
        )
        if not waiting:
            return
        reservation = waiting[0]
        reservation.status = "ready"
        reservation.ready_on = date.today().isoformat()
        reservation.save()


def is_overdue(loan: BookLoan, today: Optional[date] = None) -> bool:
    """Check whether an unreturned loan is past its due date."""
    current_date = today or date.today()
    return loan.returned_on is None and loan.due_on < current_date.isoformat()


def calculate_fine_paise(loan: BookLoan, today: Optional[date] = None) -> int:
    """Calculate an uncapped fine at ₹5 per overdue day."""
    due_date = date.fromisoformat(loan.due_on)
    end_date = (
        date.fromisoformat(loan.returned_on)
        if loan.returned_on is not None
        else today or date.today()
    )
    overdue_days = max((end_date - due_date).days, 0)
    return overdue_days * FINE_RATE_PAISE_PER_DAY


def format_inr(amount_paise: int) -> str:
    """Format paise as an INR amount without using floating-point arithmetic."""
    rupees, paise = divmod(amount_paise, 100)
    return f"₹{rupees:,}.{paise:02d}"
