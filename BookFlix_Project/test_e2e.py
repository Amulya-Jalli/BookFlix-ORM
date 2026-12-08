"""End-to-end test for the FastAPI app using TestClient (no live server)."""
import os
import re
import sqlite3
import tempfile
import base64
import xml.etree.ElementTree as ET
from datetime import date, timedelta

# Point DB at a temp file before importing the app
tmpdb = tempfile.mktemp(suffix=".db")
os.environ["DATABASE_URL"] = tmpdb

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# Confirm legacy book tables receive a default inventory count.
from app.database import init_db, db
from app.models import Book, BookLoan, Reservation, Student
legacy_db = tempfile.mktemp(suffix=".db")
legacy_connection = sqlite3.connect(legacy_db)
legacy_connection.execute(
    "CREATE TABLE student (id INTEGER PRIMARY KEY, name VARCHAR(100), "
    "email VARCHAR(200), age INTEGER, course VARCHAR(100), is_active INTEGER)"
)
legacy_connection.execute(
    "INSERT INTO student (name, email, age, course, is_active) VALUES (?, ?, ?, ?, ?)",
    ("Legacy Member", None, None, None, 1),
)
legacy_connection.execute(
    "CREATE TABLE book (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, "
    "author VARCHAR(150) NOT NULL, book_type VARCHAR(80) NOT NULL, is_active INTEGER)"
)
legacy_connection.execute(
    "INSERT INTO book (title, author, book_type, is_active) VALUES (?, ?, ?, ?)",
    ("Legacy Title", "Legacy Author", "Legacy Category", 1),
)
legacy_connection.commit()
legacy_connection.close()
db.db_path = legacy_db
init_db()
assert Book.get(id=1).total_copies == 1
assert Book.get(id=1).isbn is None
assert Book.get(id=1).description is None
assert Book.get(id=1).publication_year is None
assert Book.get(id=1).cover_image is None
assert Book.get(id=1).cover_media_type is None
assert Student.get(id=1).interests is None
db.close()
os.remove(legacy_db)

# Initialize a clean database for the end-to-end flows.
db.db_path = tmpdb
init_db()


def dashboard_counts():
    content = client.get("/").content
    metric_ids = (
        "total-books-count",
        "total-members-count",
        "currently-issued-count",
        "overdue-books-count",
        "available-books-count",
    )
    counts = {}
    for metric_id in metric_ids:
        match = re.search(
            rb'id="' + metric_id.encode() + rb'">(\d+)</h2>',
            content,
        )
        assert match, f"Dashboard metric missing: {metric_id}"
        counts[metric_id] = int(match.group(1))
    return counts

# 1. Dashboard
r = client.get("/")
assert r.status_code == 200, r.text
assert b"Dashboard" in r.content
assert b"Total Books" in r.content
assert b"Total Members" in r.content
assert b"Currently Issued" in r.content
assert b"Overdue Books" in r.content
assert b"Available Books" in r.content
assert b"Recent Students" not in r.content
assert b"Recently Added Books" not in r.content
assert dashboard_counts() == {
    "total-books-count": 0,
    "total-members-count": 0,
    "currently-issued-count": 0,
    "overdue-books-count": 0,
    "available-books-count": 0,
}
print("1. Dashboard OK")
print("Book copy migration OK")

# 2. Student list (empty)
r = client.get("/students")
assert r.status_code == 200
assert b"Members" in r.content
print("2. Student list OK")

# 3. New student form
r = client.get("/students/new")
assert r.status_code == 200
assert b"Register a Member" in r.content
assert b"Reading interests" in r.content
print("3. New student form OK")

# 4. Create student
r = client.post("/students", data={
    "name": "Alice Smith",
    "email": "alice@example.com",
    "age": "20",
    "course": "Computer Science",
    "interests": "Fantasy, Science Fiction, Adventure",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303, r.text  # redirect after create
print("4. Create student OK")
r = client.post("/students", data={
    "name": "Bob Jones",
    "email": "bob@example.com",
    "age": "22",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303, r.text

# 5. Student list now has Alice
r = client.get("/students")
assert r.status_code == 200
assert b"Members" in r.content
assert b"Alice Smith" in r.content
assert b'class="student-avatar' in r.content
assert re.search(rb'class="student-avatar[^"]*"[^>]*>\s*A\s*</div>', r.content)
assert r.content.index(b'class="student-avatar') < r.content.index(b"Alice Smith")
print("5. Student list shows Alice OK")

# 6. Search filter
r = client.get("/students", params={"search": "Alice"})
assert r.status_code == 200
assert b"Alice Smith" in r.content
r = client.get("/students", params={"search": "bob@example.com"})
assert b"Bob Jones" in r.content
r = client.get("/students", params={"search": "ALICE@EXAMPLE.COM"})
assert b"Alice Smith" in r.content
print("6. Search filter OK")

# 7. Student detail
# Alice should be id=1
r = client.get("/students/1")
assert r.status_code == 200
assert b"Member Details" in r.content
assert b"Alice Smith" in r.content
assert b"No borrowing history yet" in r.content
print("7. Student detail OK")

# 8. Edit form
r = client.get("/students/1/edit")
assert r.status_code == 200
assert b"Edit Member" in r.content
assert b"Alice Smith" in r.content
print("8. Edit form OK")

# 9. Update student
r = client.post("/students/1/edit", data={
    "name": "Alice Updated",
    "email": "alice2@example.com",
    "age": "21",
    "course": "Data Science",
    "interests": "Fantasy, Science Fiction, Adventure",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303
r = client.get("/students/1")
assert b"Alice Updated" in r.content
assert b"Data Science" in r.content
assert b"Fantasy, Science Fiction, Adventure" in r.content
assert b"Borrowing History" in r.content
print("9. Update student OK")

r = client.get("/recommendations")
assert r.status_code == 200
assert b"Choose a member to get started" in r.content
assert client.get("/recommendations", params={"student_id": 999}).status_code == 404
print("Personalized recommendation page routes OK")

# 10. Book list
r = client.get("/books")
assert r.status_code == 200
assert b"Books" in r.content
assert b"bookflix-page" in r.content
print("10. Book list OK")

# 11. New book form
r = client.get("/books/new")
assert r.status_code == 200
assert b"Add a Book" in r.content
assert b"ISBN" in r.content
print("11. New book form OK")

# 12. Create a book
r = client.post("/books", data={
    "title": "The Hobbit",
    "author": "J.R.R. Tolkien",
    "isbn": "978-0-306-40615-7",
    "book_type": "Fantasy",
    "total_copies": "2",
    "is_active": "on",
    "description": "An adventurous fantasy title in the library collection.",
    "publication_year": "1937",
}, follow_redirects=False)
assert r.status_code == 303, r.text
print("12. Create book OK")

# 13. Book list displays author and type
r = client.get("/books")
assert r.status_code == 200
assert b"The Hobbit" in r.content
assert b"J.R.R. Tolkien" in r.content
assert b"978-0-306-40615-7" in r.content
assert b"Fantasy" in r.content
assert b"2 available / 2" in r.content
assert b'id="book-category"' in r.content
assert b'src="/books/1/cover"' in r.content
assert b'class="bookflix-grid"' in r.content
assert b'data-book-id="1"' in r.content
assert b"Trending Books" in r.content
assert b"Most Borrowed Books" in r.content
assert b"Programming &amp; Technology" in r.content
cover_response = client.get("/books/1/cover.svg")
assert cover_response.status_code == 200
assert cover_response.headers["content-type"].startswith("image/svg+xml")
assert b"The Hobbit" in cover_response.content
ET.fromstring(cover_response.content)
placeholder_response = client.get("/books/1/cover")
assert placeholder_response.status_code == 200
assert placeholder_response.headers["content-type"].startswith("image/svg+xml")
assert client.get("/books/999/cover.svg").status_code == 404
assert client.get("/books/999/cover").status_code == 404
special_title = 'The <Hobbit> & "Friends"'
special_book_response = client.post("/books", data={
    "title": special_title,
    "author": "A. <Writer>",
    "book_type": "Fantasy",
    "total_copies": "1",
    "is_active": "on",
}, follow_redirects=False)
assert special_book_response.status_code == 303
special_book = Book.all()[-1]
special_cover = client.get(f"/books/{special_book.id}/cover.svg")
assert special_cover.status_code == 200
special_svg = ET.fromstring(special_cover.content)
svg_namespace = "{http://www.w3.org/2000/svg}"
assert special_svg.find(f"{svg_namespace}title").text == f"{special_title} by A. <Writer>"
assert client.post(
    f"/books/{special_book.id}/delete",
    follow_redirects=False,
).status_code == 303
print("13. Book list shows title, author, and type OK")
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 0,
    "overdue-books-count": 0,
    "available-books-count": 2,
}

# 14. Search by title and author; filter by category
r = client.get("/books", params={"search": "Hobbit"})
assert r.status_code == 200
assert b"The Hobbit" in r.content
r = client.get("/books", params={"search": "Tolkien"})
assert r.status_code == 200
assert b"The Hobbit" in r.content
r = client.get("/books", params={"search": "978-0-306-40615-7"})
assert b"The Hobbit" in r.content
r = client.get("/books", params={"search": "9780306406157"})
assert b"The Hobbit" in r.content
r = client.get("/books", params={"category": "Fantasy"})
assert b"The Hobbit" in r.content
r = client.get("/books", params={"availability": "available"})
assert b"The Hobbit" in r.content
r = client.get("/books", params={"availability": "issued"})
assert b"The Hobbit" not in r.content
r = client.get("/books", params={"search": "Tolkien", "category": "Fantasy"})
assert b"The Hobbit" in r.content
r = client.get("/books", params={"category": "Science"})
assert b"The Hobbit" not in r.content
r = client.post("/books", data={
    "title": "Zebra Guide",
    "author": "A. Writer",
    "isbn": "978-1-234-56789-0",
    "book_type": "Science",
    "total_copies": "1",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303
r = client.get("/books", params={"sort": "recent"})
assert b'data-book-id="2"' in r.content
assert r.content.rfind(b"Zebra Guide") < r.content.rfind(b"The Hobbit")
r = client.get("/books", params={"sort": "title"})
assert r.content.rfind(b"The Hobbit") < r.content.rfind(b"Zebra Guide")
r = client.get("/books", params={"sort": "popular"})
assert r.status_code == 200
r = client.get("/books", params={
    "search": "9781234567890",
    "category": "Science",
    "sort": "recent",
})
assert b"Zebra Guide" in r.content
assert b"The Hobbit" not in r.content
assert client.post("/books/2/delete", follow_redirects=False).status_code == 303
print("14. Book search, category filtering, and sorting OK")

# 15. Book detail and edit
r = client.get("/books/1")
assert r.status_code == 200
assert b"The Hobbit" in r.content
assert b"J.R.R. Tolkien" in r.content
r = client.get("/books/1/edit")
assert r.status_code == 200
assert b"Edit Book" in r.content
print("15. Book detail and edit form OK")

# 16. Update book
r = client.post("/books/1/edit", data={
    "title": "The Hobbit: There and Back Again",
    "author": "J.R.R. Tolkien",
    "isbn": "978-0-306-40615-7",
    "book_type": "Adventure",
    "total_copies": "2",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303
r = client.get("/books/1")
assert b"The Hobbit: There and Back Again" in r.content
assert b"978-0-306-40615-7" in r.content
assert b"Adventure" in r.content
assert b"1937" in r.content
assert b"An adventurous fantasy title in the library collection." in r.content
cover_response = client.get("/books/1/cover.svg")
assert b"The Hobbit: There and Back Again" in cover_response.content
png_cover = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/ZYcAAAAASUVORK5CYII="
)
upload_response = client.post(
    "/books/1/edit",
    data={
        "title": "The Hobbit: There and Back Again",
        "author": "J.R.R. Tolkien",
        "isbn": "978-0-306-40615-7",
        "book_type": "Adventure",
        "total_copies": "2",
        "is_active": "on",
        "description": "An adventurous fantasy title in the library collection.",
        "publication_year": "1937",
    },
    files={"cover_image": ("hobbit.png", png_cover, "image/png")},
    follow_redirects=False,
)
assert upload_response.status_code == 303
uploaded_cover = client.get("/books/1/cover")
assert uploaded_cover.status_code == 200
assert uploaded_cover.headers["content-type"].startswith("image/png")
assert uploaded_cover.content == png_cover
assert Book.get(id=1).cover_image == png_cover
assert client.post(
    "/books/1/edit",
    data={
        "title": "The Hobbit: There and Back Again",
        "author": "J.R.R. Tolkien",
        "isbn": "978-0-306-40615-7",
        "book_type": "Adventure",
        "total_copies": "2",
        "is_active": "on",
        "description": "An adventurous fantasy title in the library collection.",
        "publication_year": "1937",
        "remove_cover": "on",
    },
    follow_redirects=False,
).status_code == 303
assert client.get("/books/1/cover").headers["content-type"].startswith("image/svg+xml")
invalid_upload = client.post(
    "/books",
    data={
        "title": "Invalid Image Book",
        "author": "Test Writer",
        "book_type": "Test",
        "total_copies": "1",
    },
    files={"cover_image": ("not-image.png", b"not a png", "image/png")},
)
assert invalid_upload.status_code == 415
print("16. Update book OK")

# 17. Issue and return workflow
r = client.get("/loans")
assert r.status_code == 200
assert b"No book loans yet" in r.content
r = client.get("/loans/new", params={"book_id": 1})
assert r.status_code == 200
assert b"Alice Updated" in r.content
assert b"The Hobbit: There and Back Again" in r.content
future_due_date = (date.today() + timedelta(days=14)).isoformat()
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "1",
    "due_on": (date.today() - timedelta(days=1)).isoformat(),
}, follow_redirects=False)
assert r.status_code == 400
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "1",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
r = client.get("/loans")
assert b"The Hobbit: There and Back Again" in r.content
assert b"Alice Updated" in r.content
assert b"Issued" in r.content
member_page = client.get("/students/1")
assert b"Borrowing History" in member_page.content
assert b"The Hobbit: There and Back Again" in member_page.content
assert b"Issued" in member_page.content
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 1,
    "overdue-books-count": 0,
    "available-books-count": 1,
}
r = client.get("/books")
assert b"Available" in r.content
assert b"1 available / 2" in r.content
assert b'href="/loans/new?book_id=1"' in r.content
assert b"The Hobbit: There and Back Again" in client.get(
    "/books",
    params={"availability": "available"},
).content
assert b"The Hobbit: There and Back Again" in client.get(
    "/books",
    params={"availability": "issued"},
).content
assert client.post("/books/1/edit", data={
    "title": "The Hobbit: There and Back Again",
    "author": "J.R.R. Tolkien",
    "book_type": "Adventure",
    "total_copies": "0",
    "is_active": "on",
}).status_code == 422
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "2",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 2,
    "overdue-books-count": 0,
    "available-books-count": 0,
}
r = client.get("/books")
assert b"Currently issued" in r.content
assert b'href="/loans/new?book_id=1"' not in r.content
assert b"The Hobbit: There and Back Again" not in client.get(
    "/books",
    params={"availability": "available"},
).content
assert b"The Hobbit: There and Back Again" in client.get(
    "/books",
    params={"availability": "issued"},
).content
assert client.post("/books/1/edit", data={
    "title": "The Hobbit: There and Back Again",
    "author": "J.R.R. Tolkien",
    "book_type": "Adventure",
    "total_copies": "1",
    "is_active": "on",
}).status_code == 409
assert client.post("/loans", data={
    "book_id": "1",
    "student_id": "1",
    "due_on": future_due_date,
}).status_code == 409
assert client.post("/books/1/delete").status_code == 409
assert client.post("/students/1/delete").status_code == 409

loan = BookLoan.get(id=1)
loan.due_on = (date.today() - timedelta(days=1)).isoformat()
loan.save()
fine_page = client.get("/fines")
assert fine_page.status_code == 200
assert b"Fine Management" in fine_page.content
assert b"Pending Fines" in fine_page.content
assert b"\xe2\x82\xb95.00" in fine_page.content
assert client.post("/fines/1/payments", data={"amount": "5.01"}).status_code == 409
assert client.post("/fines/1/payments", data={"amount": "1.001"}).status_code == 400
payment_response = client.post(
    "/fines/1/payments",
    data={"amount": "2.50"},
    follow_redirects=False,
)
assert payment_response.status_code == 303, payment_response.text
fine_page = client.get("/fines")
assert b"\xe2\x82\xb92.50" in fine_page.content
payment_response = client.post(
    "/fines/1/payments",
    data={"amount": "2.50"},
    follow_redirects=False,
)
assert payment_response.status_code == 303, payment_response.text
fine_page = client.get("/fines")
assert b"Payment history (2)" in fine_page.content
assert b"Paid" in fine_page.content
assert client.post("/fines/1/payments", data={"amount": "0.01"}).status_code == 409
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 2,
    "overdue-books-count": 1,
    "available-books-count": 0,
}
r = client.get("/loans")
assert b"Overdue" in r.content
member_page = client.get("/students/1")
assert b"Overdue" in member_page.content
fine_page = client.get("/fines")
assert b"\xe2\x82\xb95.00" in fine_page.content
assert b"\xe2\x82\xb90.00" in fine_page.content

r = client.post("/loans/1/return", follow_redirects=False)
assert r.status_code == 303
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 1,
    "overdue-books-count": 0,
    "available-books-count": 1,
}
r = client.get("/loans")
assert b"Returned" in r.content
member_page = client.get("/students/1")
assert b"Returned" in member_page.content
fine_page = client.get("/fines")
assert b"Payment history (2)" in fine_page.content
assert b"\xe2\x82\xb95.00" in fine_page.content
assert b"\xe2\x82\xb90.00" in fine_page.content
assert client.post("/loans/1/return").status_code == 409
r = client.post("/loans/2/return", follow_redirects=False)
assert r.status_code == 303
assert dashboard_counts() == {
    "total-books-count": 2,
    "total-members-count": 2,
    "currently-issued-count": 0,
    "overdue-books-count": 0,
    "available-books-count": 2,
}
r = client.get("/books")
assert b"Available" in r.content
assert b"2 available / 2" in r.content
print("17. Issue, overdue, return, and copy availability metrics OK")

# 18. FIFO reservations, holds, in-app notifications, and checkout
r = client.get("/reservations")
assert r.status_code == 200
assert b"No reservations yet" in r.content
r = client.post("/students", data={
    "name": "Carol Reader",
    "email": "carol@example.com",
    "is_active": "on",
}, follow_redirects=False)
assert r.status_code == 303
assert client.post("/reservations", data={
    "book_id": "1",
    "student_id": "3",
}).status_code == 409
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "1",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "2",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
r = client.get("/books")
assert b'href="/reservations/new?book_id=1"' in r.content
r = client.get("/reservations/new", params={"book_id": 1})
assert r.status_code == 200
assert b"Join Reservation Queue" in r.content
assert client.post("/reservations", data={
    "book_id": "1",
    "student_id": "3",
}, follow_redirects=False).status_code == 303
assert client.post("/reservations", data={
    "book_id": "1",
    "student_id": "1",
}, follow_redirects=False).status_code == 303
assert Reservation.get(id=1).status == "waiting"
assert Reservation.get(id=2).status == "waiting"
assert client.post("/books/1/delete").status_code == 409
assert client.post("/students/3/delete").status_code == 409
assert client.post("/reservations", data={
    "book_id": "1",
    "student_id": "3",
}).status_code == 409
assert client.post("/loans", data={
    "book_id": "1",
    "student_id": "3",
    "due_on": future_due_date,
}).status_code == 409
r = client.get("/reservations")
assert b"Carol Reader" in r.content
assert b"#1" in r.content and b"#2" in r.content

r = client.post("/loans/3/return", follow_redirects=False)
assert r.status_code == 303
assert Reservation.get(id=1).status == "ready"
reservation_page = client.get("/reservations")
assert b"Ready for pickup" in reservation_page.content
member_page = client.get("/students/3")
assert b"Ready for pickup" in member_page.content
assert client.post("/books/1/edit", data={
    "title": "The Hobbit: There and Back Again",
    "author": "J.R.R. Tolkien",
    "isbn": "978-0-306-40615-7",
    "book_type": "Adventure",
    "total_copies": "1",
    "is_active": "on",
}).status_code == 409
assert client.post("/books/1/edit", data={
    "title": "The Hobbit: There and Back Again",
    "author": "J.R.R. Tolkien",
    "isbn": "978-0-306-40615-7",
    "book_type": "Adventure",
    "total_copies": "2",
    "is_active": "",
}).status_code == 409
assert client.post("/loans", data={
    "book_id": "1",
    "student_id": "2",
    "due_on": future_due_date,
}).status_code == 409
assert client.post("/reservations/1/cancel", follow_redirects=False).status_code == 303
assert Reservation.get(id=1).status == "cancelled"
assert Reservation.get(id=2).status == "ready"
assert client.get("/loans/new", params={"reservation_id": 1}).status_code == 409
r = client.get("/loans/new", params={"reservation_id": 2})
assert r.status_code == 200
assert b"held for Alice Updated" in r.content
assert client.post("/loans", data={
    "book_id": "1",
    "student_id": "2",
    "reservation_id": "2",
    "due_on": future_due_date,
}).status_code == 409
r = client.post("/loans", data={
    "book_id": "1",
    "student_id": "1",
    "reservation_id": "2",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
assert Reservation.get(id=2).status == "fulfilled"
assert client.post("/loans/4/return", follow_redirects=False).status_code == 303
assert client.post("/loans/5/return", follow_redirects=False).status_code == 303
assert client.post("/students/3/delete", follow_redirects=False).status_code == 303
print("18. FIFO reservations and held-copy checkout OK")

# 19. Interest-, history-, popular-, and trend-based recommendations
for title, author, book_type in (
    ("Dune", "Frank Herbert", "Science Fiction"),
    ("The Name of the Wind", "Patrick Rothfuss", "Fantasy"),
    ("The Hobbit Companion", "J.R.R. Tolkien", "Adventure"),
):
    r = client.post("/books", data={
        "title": title,
        "author": author,
        "book_type": book_type,
        "total_copies": "1",
        "is_active": "on",
    }, follow_redirects=False)
    assert r.status_code == 303

dune = Book.filter(title="Dune").first()
assert dune is not None
r = client.post("/loans", data={
    "book_id": str(dune.id),
    "student_id": "2",
    "due_on": future_due_date,
}, follow_redirects=False)
assert r.status_code == 303
dune_loan = BookLoan.filter(book_id=dune.id).first()
assert dune_loan is not None
assert client.post(
    f"/loans/{dune_loan.id}/return",
    follow_redirects=False,
).status_code == 303
older_issue_date = (date.today() - timedelta(days=31)).isoformat()
older_return_date = (date.today() - timedelta(days=20)).isoformat()
BookLoan.create(
    book_id=dune.id,
    student_id=2,
    issued_on=older_issue_date,
    due_on=older_return_date,
    returned_on=older_return_date,
)

r = client.get("/recommendations", params={"student_id": 1})
assert r.status_code == 200
assert b"Picked for Alice Updated" in r.content
assert b"Matches your interest: Science Fiction" in r.content
assert b"Similar category: Adventure" in r.content
assert b"By an author you have borrowed" in r.content
personalized_section = r.content.split(
    b'id="personalized-recommendations"',
    1,
)[1].split(b'id="trending-books"', 1)[0]
assert b"Dune" in personalized_section
assert b"The Hobbit Companion" in personalized_section
assert b"The Hobbit: There and Back Again" not in personalized_section
trending_section = r.content.split(b'id="trending-books"', 1)[1].split(
    b'id="popular-books"',
    1,
)[0]
popular_section = r.content.split(b'id="popular-books"', 1)[1].split(
    b'id="reading-history"',
    1,
)[0]
assert b"Dune" in trending_section
assert b"Dune" in popular_section
assert b"1 recent loans" in trending_section
assert b"2 total loans" in popular_section
assert b"The Hobbit: There and Back Again" in r.content
for recommendation_book in (
    dune,
    Book.filter(title="The Name of the Wind").first(),
    Book.filter(title="The Hobbit Companion").first(),
):
    assert recommendation_book is not None
    assert client.post(
        f"/books/{recommendation_book.id}/delete",
        follow_redirects=False,
    ).status_code == 303
print("19. Member book recommendations and popularity OK")

# 20. Courses have been replaced by Books
r = client.get("/courses")
assert r.status_code == 404
print("20. Courses route removed OK")

# 21. Delete book
r = client.post("/books/1/delete", follow_redirects=False)
assert r.status_code == 303
r = client.get("/books")
assert b"The Hobbit: There and Back Again" not in r.content
print("21. Delete book OK")

# 22. Delete student
r = client.post("/students/1/delete", follow_redirects=False)
assert r.status_code == 303
r = client.get("/students")
assert b"Alice Updated" not in r.content
print("22. Delete student OK")
assert client.post("/students/2/delete", follow_redirects=False).status_code == 303

db.close()
os.remove(tmpdb)
print()
print("=== ALL END-TO-END TESTS PASSED ===")
