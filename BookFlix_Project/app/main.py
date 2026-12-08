"""FastAPI application entry point.

Sets up the FastAPI app, Jinja2 templates, static files, startup/shutdown
events, and includes all route routers.
"""

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.database import init_db, templates
from app.routers import students, books, loans, fines, reservations, recommendations
from app.library import (
    active_loans,
    available_copy_counts,
    is_overdue,
)

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

# FastAPI app instance
app = FastAPI(
    title="BookFlix",
    description="A smart digital library management system built with MiniORM and SQLite.",
    version="1.0.0",
)

# Static files (CSS)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include routers
app.include_router(students.router)
app.include_router(books.router)
app.include_router(loans.router)
app.include_router(fines.router)
app.include_router(reservations.router)
app.include_router(recommendations.router)


@app.on_event("startup")
def on_startup():
    """Initialize the database (create tables) on startup."""
    init_db()


@app.get("/", name="dashboard")
async def dashboard(request: Request):
    """Home dashboard showing quick stats."""
    from app.models import Student, Book

    total_books = sum(book.total_copies for book in Book.all())
    total_members = Student.count()
    current_loans = active_loans()
    currently_issued = len(current_loans)
    overdue_books = sum(is_overdue(loan) for loan in current_loans)
    available_book_count = sum(available_copy_counts().values())

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "total_books": total_books,
            "total_members": total_members,
            "currently_issued": currently_issued,
            "overdue_books": overdue_books,
            "available_book_count": available_book_count,
        },
    )