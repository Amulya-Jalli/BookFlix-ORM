"""Personalized book recommendation routes."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse

from app.database import templates
from app.library import available_copy_counts
from app.models import Book, BookLoan, Student
from app.recommendation_engine import build_recommendations

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_class=HTMLResponse, name="recommendations")
@router.get("/", include_in_schema=False)
def recommendations_page(
    request: Request,
    student_id: Optional[int] = Query(default=None),
):
    """Show recommendations, trends, popularity, and history for a member."""
    members = sorted(Student.all(), key=lambda member: member.name.casefold())
    selected_member = None
    results = None
    if student_id is not None:
        selected_member = Student.filter(id=student_id).first()
        if selected_member is None:
            raise HTTPException(status_code=404, detail="Member not found.")
        results = build_recommendations(
            selected_member,
            Book.all(),
            BookLoan.all(),
            available_copy_counts(),
        )

    return templates.TemplateResponse(
        "recommendations.html",
        {
            "request": request,
            "members": members,
            "selected_member": selected_member,
            "results": results,
        },
    )
