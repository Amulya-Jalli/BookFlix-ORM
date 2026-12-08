"""Book catalog routes: list, create, detail, edit, and delete."""

from collections import Counter
from datetime import date, timedelta
from typing import Optional, Tuple

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.book_covers import render_book_cover
from app.database import templates
from app.library import (
    active_reservation_book_ids,
    active_reservations,
    available_copy_counts,
    issued_book_ids,
    loaned_copy_counts,
    promote_waiting_reservations,
    ready_reservation_counts,
)
from app.models import Book, BookLoan

router = APIRouter(prefix="/books", tags=["books"])

MAX_COVER_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_COVER_TYPES = {"image/jpeg", "image/png", "image/webp"}
BOOK_COLLECTIONS = (
    ("trending", "Trending Books", ("__trending__",)),
    ("most-borrowed", "Most Borrowed Books", ("__popular__",)),
    ("recently-added", "Recently Added", ("__recent__",)),
    (
        "programming-technology",
        "Programming & Technology",
        ("programming", "technology", "computer", "software", "coding", "python", "java", "web", "frontend", "backend", "html", "css"),
    ),
    (
        "science-research",
        "Science & Research",
        ("science", "research", "physics", "biology", "chemistry", "mathematics", "medicine", "data"),
    ),
    (
        "fiction-novels",
        "Fiction & Novels",
        ("fiction", "novel", "fantasy", "adventure", "mystery", "romance", "literature", "story"),
    ),
    (
        "self-development",
        "Self Development",
        ("self", "development", "personal", "productivity", "business", "leadership", "psychology", "mind"),
    ),
    (
        "history-biography",
        "History & Biography",
        ("history", "biography", "memoir", "historical", "politics", "geography"),
    ),
)


def _is_valid_cover_image(content: bytes, media_type: str) -> bool:
    """Check that the uploaded bytes match a supported raster image format."""
    if media_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if media_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    return (
        media_type == "image/webp"
        and len(content) >= 12
        and content[:4] == b"RIFF"
        and content[8:12] == b"WEBP"
    )


async def _read_cover_image(
    upload: Optional[UploadFile],
) -> Tuple[Optional[bytes], Optional[str]]:
    """Read and validate a bounded raster cover upload."""
    if upload is None or not upload.filename:
        return None, None

    try:
        content = await upload.read(MAX_COVER_IMAGE_BYTES + 1)
    finally:
        await upload.close()

    if not content:
        raise HTTPException(status_code=400, detail="The cover image is empty.")
    if len(content) > MAX_COVER_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Cover images must be 5 MB or smaller.",
        )

    media_type = (upload.content_type or "").split(";", maxsplit=1)[0].lower()
    if media_type not in ALLOWED_COVER_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Upload a JPEG, PNG, or WebP cover image.",
        )
    if not _is_valid_cover_image(content, media_type):
        raise HTTPException(
            status_code=415,
            detail="The uploaded file does not match its image format.",
        )
    return content, media_type


def _parse_publication_year(value: Optional[str]) -> Optional[int]:
    """Parse an optional publication year from a book form."""
    if value is None or not value.strip():
        return None
    try:
        year = int(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Publication year must be a whole number.",
        ) from exc
    if year < 1000 or year > date.today().year + 1:
        raise HTTPException(
            status_code=422,
            detail=f"Publication year must be between 1000 and {date.today().year + 1}.",
        )
    return year


def _book_description(book: Book) -> str:
    """Return stored description text or a neutral catalog fallback."""
    description = (book.description or "").strip()
    if description:
        return description
    category = (book.book_type or "library").strip() or "library"
    author = (book.author or "an author").strip() or "an author"
    return f"Explore this {category} title by {author} from the library collection."


@router.get("", response_class=HTMLResponse, name="book_list")
@router.get("/", include_in_schema=False)
def book_list(
    request: Request,
    search: str = Query(default=""),
    category: str = Query(default=""),
    sort: str = Query(default="recent"),
    availability: str = Query(default=""),
):
    """List books with search, category filtering, and sorting."""
    all_books = Book.all()
    loans = BookLoan.all()
    loan_counts = Counter(loan.book_id for loan in loans)
    recent_cutoff = (date.today() - timedelta(days=30)).isoformat()
    recent_loan_counts = Counter(
        loan.book_id for loan in loans if loan.issued_on >= recent_cutoff
    )
    available_counts = available_copy_counts()
    issued_counts = loaned_copy_counts()
    search_text = search.strip().casefold()
    if search_text:
        normalized_isbn_search = "".join(
            character
            for character in search_text
            if character.isalnum()
        )
        books = [
            book
            for book in all_books
            if search_text in (book.title or "").casefold()
            or search_text in (book.author or "").casefold()
            or (
                book.isbn is not None
                and bool(normalized_isbn_search)
                and normalized_isbn_search
                in "".join(
                    character
                    for character in book.isbn.casefold()
                    if character.isalnum()
                )
            )
        ]
    else:
        books = all_books
    if category:
        selected_category = category.casefold()
        books = [
            book
            for book in books
            if (book.book_type or "").casefold() == selected_category
        ]
    selected_availability = (
        availability if availability in {"available", "issued"} else ""
    )
    if selected_availability == "available":
        books = [
            book for book in books if available_counts.get(book.id, 0) > 0
        ]
    elif selected_availability == "issued":
        books = [book for book in books if issued_counts.get(book.id, 0) > 0]

    selected_sort = sort if sort in {"recent", "title", "popular"} else "recent"
    if selected_sort == "title":
        books = sorted(
            books,
            key=lambda book: ((book.title or "").casefold(), book.id),
        )
    elif selected_sort == "popular":
        books = sorted(
            books,
            key=lambda book: (loan_counts.get(book.id, 0), book.id),
            reverse=True,
        )
    else:
        books = sorted(books, key=lambda book: book.id, reverse=True)

    category_source = books if search_text or category or selected_availability else all_books
    collection_books = {
        "trending": sorted(
            (
                book for book in all_books
                if recent_loan_counts.get(book.id, 0) > 0
            ),
            key=lambda book: (recent_loan_counts.get(book.id, 0), book.id),
            reverse=True,
        )[:12],
        "most-borrowed": sorted(
            (
                book for book in all_books
                if loan_counts.get(book.id, 0) > 0
            ),
            key=lambda book: (loan_counts.get(book.id, 0), book.id),
            reverse=True,
        )[:12],
        "recently-added": sorted(
            all_books,
            key=lambda book: book.id,
            reverse=True,
        )[:12],
    }
    for collection_id, _, keywords in BOOK_COLLECTIONS[3:]:
        collection_books[collection_id] = [
            book
            for book in category_source
            if any(
                keyword in (book.book_type or "").casefold()
                for keyword in keywords
            )
        ][:12]

    featured_candidates = [book for book in books if book.is_active] or books
    featured_book = (
        max(
            featured_candidates,
            key=lambda book: (loan_counts.get(book.id, 0), book.id),
        )
        if featured_candidates
        else None
    )
    collection_sections = [
        {
            "id": collection_id,
            "title": title,
            "books": collection_books.get(collection_id, []),
        }
        for collection_id, title, _ in BOOK_COLLECTIONS
    ]
    filters_active = bool(search_text or category or selected_availability)

    return templates.TemplateResponse(
        "book_list.html",
        {
            "request": request,
            "books": books,
            "all_book_count": len(all_books),
            "featured_book": featured_book,
            "featured_description": (
                _book_description(featured_book) if featured_book else ""
            ),
            "collection_sections": collection_sections,
            "book_descriptions": {
                book.id: _book_description(book) for book in all_books
            },
            "search": search,
            "category": category,
            "sort": selected_sort,
            "availability": selected_availability,
            "filters_active": filters_active,
            "categories": sorted(
                {book.book_type for book in all_books if book.book_type},
                key=str.casefold,
            ),
            "issued_book_ids": issued_book_ids(),
            "issued_copy_counts": issued_counts,
            "loan_counts": loan_counts,
            "available_copy_counts": available_counts,
            "reserved_book_ids": active_reservation_book_ids(),
        },
    )


@router.get("/new", response_class=HTMLResponse, name="book_new")
def book_new(request: Request):
    """Show the create-book form."""
    return templates.TemplateResponse("book_form.html", {"request": request, "book": None})


@router.post("", name="book_create")
@router.post("/", include_in_schema=False)
async def book_create(
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(default=""),
    book_type: str = Form(...),
    total_copies: int = Form(default=1),
    is_active: str = Form(default="on"),
    description: str = Form(default=""),
    publication_year: str = Form(default=""),
    cover_image: Optional[UploadFile] = File(default=None),
):
    """Create a book from the catalog form."""
    if total_copies < 1:
        raise HTTPException(status_code=422, detail="A book must have at least one copy.")
    description_value = description.strip()
    if len(description_value) > 2000:
        raise HTTPException(
            status_code=422,
            detail="Book descriptions must be 2000 characters or fewer.",
        )
    cover_bytes, cover_media_type = await _read_cover_image(cover_image)

    Book.create(
        title=title.strip(),
        author=author.strip(),
        isbn=isbn.strip() or None,
        book_type=book_type.strip(),
        total_copies=total_copies,
        is_active=is_active == "on",
        description=description_value or None,
        publication_year=_parse_publication_year(publication_year),
        cover_image=cover_bytes,
        cover_media_type=cover_media_type,
    )
    return RedirectResponse(url="/books", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{book_id}", response_class=HTMLResponse, name="book_detail")
def book_detail(request: Request, book_id: int):
    """Show details for a book."""
    book = Book.get(id=book_id)
    copy_counts = available_copy_counts()
    issued_counts = loaned_copy_counts()
    return templates.TemplateResponse(
        "book_detail.html",
        {
            "request": request,
            "book": book,
            "is_issued": book_id in issued_book_ids(),
            "issued_copies": issued_counts.get(book_id, 0),
            "available_copies": copy_counts.get(book_id, 0),
            "can_reserve": book.is_active and copy_counts.get(book_id, 0) == 0,
            "has_active_reservations": bool(
                active_reservations(book_id=book_id)
            ),
        },
    )


@router.get("/{book_id}/cover", name="book_cover")
def book_cover(book_id: int):
    """Serve an uploaded cover or a generated local placeholder."""
    book = Book.filter(id=book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found.")
    if book.cover_image is not None:
        if book.cover_media_type not in ALLOWED_COVER_TYPES:
            raise HTTPException(
                status_code=500,
                detail="The stored book cover has an unsupported media type.",
            )
        return Response(
            content=book.cover_image,
            media_type=book.cover_media_type,
            headers={"Cache-Control": "no-cache"},
        )
    return Response(
        content=render_book_cover(book),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/{book_id}/cover.svg", include_in_schema=False)
def book_cover_placeholder(book_id: int):
    """Serve the generated fallback cover for existing image links."""
    book = Book.filter(id=book_id).first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found.")
    return Response(
        content=render_book_cover(book),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/{book_id}/edit", response_class=HTMLResponse, name="book_edit")
def book_edit(request: Request, book_id: int):
    """Show the edit-book form."""
    book = Book.get(id=book_id)
    return templates.TemplateResponse(
        "book_form.html",
        {
            "request": request,
            "book": book,
            "issued_copies": loaned_copy_counts().get(book_id, 0),
        },
    )


@router.post("/{book_id}/edit", name="book_update")
async def book_update(
    book_id: int,
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(default=""),
    book_type: str = Form(...),
    total_copies: int = Form(default=1),
    is_active: str = Form(default=""),
    description: Optional[str] = Form(default=None),
    publication_year: Optional[str] = Form(default=None),
    cover_image: Optional[UploadFile] = File(default=None),
    remove_cover: str = Form(default=""),
):
    """Update an existing book."""
    book = Book.get(id=book_id)
    if total_copies < 1:
        raise HTTPException(status_code=422, detail="A book must have at least one copy.")
    issued_copies = loaned_copy_counts().get(book_id, 0)
    held_copies = ready_reservation_counts().get(book_id, 0)
    if total_copies < issued_copies + held_copies:
        raise HTTPException(
            status_code=409,
            detail="Total copies cannot be lower than issued copies and reservation holds.",
        )
    if is_active != "on" and held_copies:
        raise HTTPException(
            status_code=409,
            detail="Fulfil or cancel ready reservations before deactivating this book.",
        )
    if description is not None and len(description.strip()) > 2000:
        raise HTTPException(
            status_code=422,
            detail="Book descriptions must be 2000 characters or fewer.",
        )
    cover_bytes, cover_media_type = await _read_cover_image(cover_image)

    book.title = title.strip()
    book.author = author.strip()
    book.isbn = isbn.strip() or None
    book.book_type = book_type.strip()
    book.total_copies = total_copies
    book.is_active = is_active == "on"
    if description is not None:
        book.description = description.strip() or None
    if publication_year is not None:
        book.publication_year = _parse_publication_year(publication_year)
    if cover_bytes is not None:
        book.cover_image = cover_bytes
        book.cover_media_type = cover_media_type
    elif remove_cover == "on":
        book.cover_image = None
        book.cover_media_type = None
    book.save()
    promote_waiting_reservations(book_id)
    return RedirectResponse(url=f"/books/{book_id}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{book_id}/delete", name="book_delete")
def book_delete(book_id: int):
    """Delete a book from the catalog."""
    book = Book.get(id=book_id)
    if book_id in issued_book_ids() or active_reservations(book_id=book_id):
        raise HTTPException(
            status_code=409,
            detail="Resolve active loans and reservations before removing this book.",
        )
    book.delete()
    return RedirectResponse(url="/books", status_code=status.HTTP_303_SEE_OTHER)
