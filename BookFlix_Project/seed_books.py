"""Add sample public-domain books to the library catalog."""

from app.database import init_db
from app.models import Book

SAMPLE_BOOKS = [
    ("Pride and Prejudice", "Jane Austen", "Classic"),
    ("Frankenstein", "Mary Shelley", "Gothic Fiction"),
    ("Alice's Adventures in Wonderland", "Lewis Carroll", "Fantasy"),
    ("The Adventures of Sherlock Holmes", "Arthur Conan Doyle", "Mystery"),
    ("The Time Machine", "H. G. Wells", "Science Fiction"),
    ("Little Women", "Louisa May Alcott", "Classic"),
    ("Dracula", "Bram Stoker", "Gothic Fiction"),
    ("The Wonderful Wizard of Oz", "L. Frank Baum", "Fantasy"),
    ("The Secret Garden", "Frances Hodgson Burnett", "Children's Fiction"),
    ("The Adventures of Tom Sawyer", "Mark Twain", "Adventure"),
    ("Python Crash Course", "Eric Matthes", "Python"),
    ("Head First Java", "Kathy Sierra and Bert Bates", "Java"),
    ("Artificial Intelligence: A Modern Approach", "Stuart Russell and Peter Norvig", "AI"),
    (
        "Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow",
        "Aurelien Geron",
        "Machine Learning",
    ),
    ("HTML and CSS: Design and Build Websites", "Jon Duckett", "HTML"),
    ("CSS: The Definitive Guide", "Eric A. Meyer and Estelle Weyl", "CSS"),
    ("Learning React", "Alex Banks and Eve Porcello", "Frontend"),
    ("Flask Web Development", "Miguel Grinberg", "Backend"),
]


def seed_books() -> int:
    """Insert missing sample titles without duplicating existing books."""
    init_db()
    existing = {
        (book.title.casefold(), book.author.casefold())
        for book in Book.all()
    }
    added = 0

    for title, author, book_type in SAMPLE_BOOKS:
        key = (title.casefold(), author.casefold())
        if key in existing:
            continue

        Book.create(title=title, author=author, book_type=book_type)
        existing.add(key)
        added += 1

    return added


if __name__ == "__main__":
    print(f"Added {seed_books()} sample books.")
