"""SQLite connection management for MiniORM.

All database operations go through this module. Every query uses parameterized
statements (``?`` placeholders) to prevent SQL injection.
"""

import sqlite3
from typing import Any, List, Optional, Tuple
from contextlib import contextmanager


class Database:
    """Manages a single SQLite connection for the application.

    Example:
        db = Database("db/students.db")
        db.execute("INSERT INTO students (name) VALUES (?)", ("Alice",))
        row = db.fetchone("SELECT * FROM students WHERE id = ?", (1,))
    """

    def __init__(self, db_path: str = "db/students.db"):
        self.db_path = db_path
        self._connection: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        """Open (or reuse) the SQLite connection.

        ``check_same_thread=False`` lets the single connection be used across
        threads (e.g. FastAPI/Starlette handles each request in a worker
        thread). For a small single-writer app like this that is safe and
        keeps the code simple.
        """
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path, check_same_thread=False)
            # Access columns by name (row["column"]) instead of by index
            self._connection.row_factory = sqlite3.Row
        return self._connection

    def close(self) -> None:
        """Close the SQLite connection if it is open."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    @contextmanager
    def cursor(self):
        """Provide a transactional cursor scope.

        Commits on success, rolls back on exception, and closes the cursor.
        """
        conn = self.connect()
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()

    def execute(self, sql: str, params: Tuple = ()) -> sqlite3.Cursor:
        """Execute a parameterized SQL statement and return the cursor."""
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur

    def fetchone(self, sql: str, params: Tuple = ()) -> Optional[sqlite3.Row]:
        """Execute a query and return a single row (or None)."""
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def fetchall(self, sql: str, params: Tuple = ()) -> List[sqlite3.Row]:
        """Execute a query and return all rows."""
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


# Default database instance. Apps can create their own Database() instance.
db = Database()