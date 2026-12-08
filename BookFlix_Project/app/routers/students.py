"""Member routes: list, create, detail, edit, and delete."""

from fastapi import APIRouter, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.database import templates
from app.library import active_reservations, is_overdue, issued_student_ids
from app.models import Book, BookLoan, Reservation, Student

router = APIRouter(prefix="/students", tags=["members"])


@router.get("", response_class=HTMLResponse, name="student_list")
@router.get("/", include_in_schema=False)
def student_list(request: Request, search: str = Query(default="")):
    """List members, optionally filtered by name or email."""
    students = Student.all()
    if search:
        search_text = search.strip().casefold()
        students = [
            student
            for student in students
            if search_text in student.name.casefold()
            or (
                student.email is not None
                and search_text in student.email.casefold()
            )
        ]
    return templates.TemplateResponse(
        "student_list.html",
        {
            "request": request,
            "students": students,
            "search": search,
            "issued_student_ids": issued_student_ids(),
        },
    )


@router.get("/new", response_class=HTMLResponse, name="student_new")
def student_new(request: Request):
    """Show the register-member form."""
    return templates.TemplateResponse("student_form.html", {"request": request, "student": None})


@router.post("", name="student_create")
@router.post("/", include_in_schema=False)
def student_create(
    request: Request,
    name: str = Form(...),
    email: str = Form(default=""),
    age: str = Form(default=""),
    course: str = Form(default=""),
    interests: str = Form(default=""),
    is_active: str = Form(default="on"),
):
    """Register a new member."""
    age_val = int(age) if age.strip() else None
    is_active_val = is_active == "on"

    try:
        Student.create(
            name=name,
            email=email or None,
            age=age_val,
            course=course or None,
            interests=interests.strip() or None,
            is_active=is_active_val,
        )
    except Exception:
        return templates.TemplateResponse(
            "student_form.html",
            {"request": request, "student": None, "error": "Failed to register member."},
        )
    return RedirectResponse(url="/students", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{student_id}", response_class=HTMLResponse, name="student_detail")
def student_detail(request: Request, student_id: int):
    """Show member details and borrowing history."""
    student = Student.get(id=student_id)
    books_by_id = {book.id: book for book in Book.all()}
    loans = sorted(
        BookLoan.filter(student_id=student_id).all(),
        key=lambda loan: loan.issued_on,
        reverse=True,
    )
    loan_history = [
        {
            "book_id": loan.book_id if loan.book_id in books_by_id else None,
            "book_title": (
                books_by_id[loan.book_id].title
                if loan.book_id in books_by_id
                else f"Removed book #{loan.book_id}"
            ),
            "issued_on": loan.issued_on,
            "due_on": loan.due_on,
            "returned_on": loan.returned_on,
            "overdue": is_overdue(loan),
        }
        for loan in loans
    ]
    member_reservations = sorted(
        Reservation.filter(student_id=student_id).all(),
        key=lambda reservation: reservation.id,
        reverse=True,
    )
    reservation_history = [
        {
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
            "reserved_on": reservation.reserved_on,
            "ready_on": reservation.ready_on,
            "status": reservation.status,
        }
        for reservation in member_reservations
    ]
    return templates.TemplateResponse(
        "student_detail.html",
        {
            "request": request,
            "student": student,
            "interests": [
                interest.strip()
                for interest in (student.interests or "").split(",")
                if interest.strip()
            ],
            "has_active_loan": student_id in issued_student_ids(),
            "has_active_reservation": bool(
                active_reservations(student_id=student_id)
            ),
            "loan_history": loan_history,
            "reservation_history": reservation_history,
        },
    )


@router.get("/{student_id}/edit", response_class=HTMLResponse, name="student_edit")
def student_edit(request: Request, student_id: int):
    """Show the edit-member form pre-filled with existing data."""
    student = Student.get(id=student_id)
    return templates.TemplateResponse(
        "student_form.html", {"request": request, "student": student}
    )


@router.post("/{student_id}/edit", name="student_update")
def student_update(
    request: Request,
    student_id: int,
    name: str = Form(...),
    email: str = Form(default=""),
    age: str = Form(default=""),
    course: str = Form(default=""),
    interests: str = Form(default=""),
    is_active: str = Form(default=""),
):
    """Update an existing member."""
    student = Student.get(id=student_id)
    if is_active != "on" and active_reservations(student_id=student_id):
        raise HTTPException(
            status_code=409,
            detail="Cancel active reservations before deactivating this member.",
        )
    student.name = name
    student.email = email or None
    student.age = int(age) if age.strip() else None
    student.course = course or None
    student.interests = interests.strip() or None
    student.is_active = is_active == "on"
    student.save()
    return RedirectResponse(url=f"/students/{student_id}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{student_id}/delete", name="student_delete")
def student_delete(student_id: int):
    """Delete a member."""
    student = Student.get(id=student_id)
    if student_id in issued_student_ids() or active_reservations(student_id=student_id):
        raise HTTPException(
            status_code=409,
            detail="Resolve this member's active loans and reservations before deleting the member.",
        )
    student.delete()
    return RedirectResponse(url="/students", status_code=status.HTTP_303_SEE_OTHER)