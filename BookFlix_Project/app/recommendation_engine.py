"""History-, interest-, and circulation-based book recommendations."""

import re
from collections import Counter
from datetime import date, timedelta
from typing import Dict, List, Optional

from app.library import is_overdue
from app.models import Book, BookLoan, Student


def _contains_term(value: str, term: str) -> bool:
    """Match an interest as a whole word or phrase, not as a letter fragment."""
    return re.search(
        rf"(?<!\w){re.escape(term)}(?!\w)",
        value.casefold(),
    ) is not None


def build_recommendations(
    member: Student,
    books: List[Book],
    loans: List[BookLoan],
    available_copies: Dict[int, int],
    today: Optional[date] = None,
) -> Dict[str, List[dict]]:
    """Build personalized, popular, trending, and history rows for one member."""
    current_date = today or date.today()
    books_by_id = {book.id: book for book in books}
    member_loans = sorted(
        (loan for loan in loans if loan.student_id == member.id),
        key=lambda loan: (loan.issued_on, loan.id),
        reverse=True,
    )
    read_book_ids = {loan.book_id for loan in member_loans}
    history_books = [
        books_by_id[book_id]
        for book_id in read_book_ids
        if book_id in books_by_id
    ]
    read_authors = {book.author.casefold() for book in history_books}
    read_categories = {book.book_type.casefold() for book in history_books}
    interests_by_key = {}
    for term in re.split(r"[,;\n]+", member.interests or ""):
        cleaned_term = term.strip()
        if cleaned_term:
            interests_by_key.setdefault(cleaned_term.casefold(), cleaned_term)
    interest_terms = set(interests_by_key)

    loan_counts = Counter(loan.book_id for loan in loans)
    trending_counts = Counter(
        loan.book_id
        for loan in loans
        if current_date - timedelta(days=30)
        <= date.fromisoformat(loan.issued_on)
        <= current_date
    )
    candidates = [
        book
        for book in books
        if book.is_active and book.id not in read_book_ids
    ]

    personalized = []
    for book in candidates:
        score = 0
        reasons = []
        if book.author.casefold() in read_authors:
            score += 5
            reasons.append("By an author you have borrowed")
        if book.book_type.casefold() in read_categories:
            score += 3
            reasons.append(f"Similar category: {book.book_type}")
        for interest in sorted(interest_terms):
            display_interest = interests_by_key[interest]
            if _contains_term(book.book_type, interest):
                score += 4
                reasons.append(f"Matches your interest: {display_interest}")
            elif _contains_term(book.title, interest) or _contains_term(book.author, interest):
                score += 2
                reasons.append(f"Matches your interest: {display_interest}")
        if score:
            personalized.append(
                {
                    "book": book,
                    "score": score,
                    "reasons": reasons,
                    "available_copies": available_copies.get(book.id, 0),
                    "borrow_count": loan_counts[book.id],
                }
            )
    personalized.sort(
        key=lambda item: (
            -item["score"],
            -item["borrow_count"],
            -item["book"].id,
        )
    )

    def ranked_books(counts: Counter, limit: int = 6) -> List[dict]:
        ranked = sorted(
            (
                (book, counts[book.id])
                for book in books
                if book.is_active
                and counts[book.id] > 0
            ),
            key=lambda item: (-item[1], -item[0].id),
        )
        return [
            {
                "book": book,
                "borrow_count": count,
                "available_copies": available_copies.get(book.id, 0),
                "already_read": book.id in read_book_ids,
            }
            for book, count in ranked[:limit]
        ]

    history = [
        {
            "loan": loan,
            "book": books_by_id.get(loan.book_id),
            "book_title": (
                books_by_id[loan.book_id].title
                if loan.book_id in books_by_id
                else f"Removed book #{loan.book_id}"
            ),
            "status": (
                "Returned"
                if loan.returned_on is not None
                else "Overdue"
                if is_overdue(loan, current_date)
                else "Issued"
            ),
        }
        for loan in member_loans
    ]
    return {
        "interests": sorted(interests_by_key.values(), key=str.casefold),
        "history": history,
        "personalized": personalized[:6],
        "popular": ranked_books(loan_counts),
        "trending": ranked_books(trending_counts),
    }
