"""Database setup for the FastAPI app using our custom MiniORM.

Reads DATABASE_URL from .env (defaults to db/students.db), creates the
SQLite connection, configures Jinja2 templates, and registers the domain
models so their tables are created automatically on startup.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from miniorm import db, create_all
from app.models import Student, Book, BookLoan, FinePayment, Reservation  # noqa: F401  (registers models)

# Load environment variables from .env
load_dotenv()

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "app" / "templates"

# Configure the MiniORM database path
DB_PATH = os.getenv("DATABASE_URL", "db/students.db")
db.db_path = DB_PATH

# Ensure the db directory exists
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# Jinja2 templates (shared across routers)
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# All domain models (tables will be created automatically)
MODELS = [Student, Book, BookLoan, FinePayment, Reservation]


def init_db() -> None:
    """Create all tables if they do not exist."""
    create_all(MODELS)
    book_columns = {row["name"] for row in db.fetchall("PRAGMA table_info(book)")}
    if "total_copies" not in book_columns:
        db.execute(
            "ALTER TABLE book ADD COLUMN total_copies INTEGER NOT NULL DEFAULT 1"
        )
    if "isbn" not in book_columns:
        db.execute("ALTER TABLE book ADD COLUMN isbn VARCHAR(30)")
    if "description" not in book_columns:
        db.execute("ALTER TABLE book ADD COLUMN description TEXT")
    if "publication_year" not in book_columns:
        db.execute("ALTER TABLE book ADD COLUMN publication_year INTEGER")
    if "cover_image" not in book_columns:
        db.execute("ALTER TABLE book ADD COLUMN cover_image BLOB")
    if "cover_media_type" not in book_columns:
        db.execute("ALTER TABLE book ADD COLUMN cover_media_type VARCHAR(30)")
    student_columns = {
        row["name"] for row in db.fetchall("PRAGMA table_info(student)")
    }
    if "interests" not in student_columns:
        db.execute("ALTER TABLE student ADD COLUMN interests VARCHAR(400)")


def get_db():
    """Yield the MiniORM database instance (for dependency injection)."""
    return db