"""Query builder and CRUD operations for MiniORM.

QuerySet provides chainable filtering (filter, limit, offset) and execution
methods (all, first, count). All SQL uses parameterized ``?`` placeholders.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TYPE_CHECKING, TypeVar
from .connection import db
from .exceptions import RecordNotFound

if TYPE_CHECKING:
    from .model import Model

T = TypeVar("T", bound="Model")


class QuerySet:
    """Lazy query builder for a model.

    Example::

        qs = QuerySet(Student).filter(age__gte=18).limit(10)
        students = qs.all()
    """

    def __init__(self, model: Type[Model]):
        self.model = model
        self._filters: List[str] = []
        self._params: List[Any] = []
        self._limit: Optional[int] = None
        self._offset: Optional[int] = None

    def filter(self, **kwargs) -> "QuerySet":
        """Add filter conditions.

        Supported lookups (suffix after ``__``):
            exact, gte, lte, gt, lt, contains
        """
        for key, value in kwargs.items():
            if "__" in key:
                field_name, lookup = key.rsplit("__", 1)
            else:
                field_name, lookup = key, "exact"

            if lookup == "exact":
                self._filters.append(f"{field_name} = ?")
                self._params.append(value)
            elif lookup == "gte":
                self._filters.append(f"{field_name} >= ?")
                self._params.append(value)
            elif lookup == "lte":
                self._filters.append(f"{field_name} <= ?")
                self._params.append(value)
            elif lookup == "gt":
                self._filters.append(f"{field_name} > ?")
                self._params.append(value)
            elif lookup == "lt":
                self._filters.append(f"{field_name} < ?")
                self._params.append(value)
            elif lookup == "contains":
                self._filters.append(f"{field_name} LIKE ?")
                self._params.append(f"%{value}%")
            else:
                raise ValueError(f"Unsupported lookup: {lookup}")
        return self

    def limit(self, n: int) -> "QuerySet":
        self._limit = n
        return self

    def offset(self, n: int) -> "QuerySet":
        self._offset = n
        return self

    def _build_select(self, columns: str = "*") -> str:
        sql = f"SELECT {columns} FROM {self.model._table_name}"
        if self._filters:
            sql += " WHERE " + " AND ".join(self._filters)
        if self._limit is not None:
            sql += f" LIMIT {self._limit}"
        if self._offset is not None:
            sql += f" OFFSET {self._offset}"
        return sql

    def all(self) -> List[Model]:
        """Execute the query and return a list of model instances."""
        sql = self._build_select()
        rows = db.fetchall(sql, tuple(self._params))
        return [self._row_to_instance(row) for row in rows]

    def first(self) -> Optional[Model]:
        """Execute the query and return the first instance (or None)."""
        rows = self.limit(1).all()
        return rows[0] if rows else None

    def count(self) -> int:
        """Return the number of rows matching the current filters."""
        sql = self._build_select(columns="COUNT(*) as cnt")
        row = db.fetchone(sql, tuple(self._params))
        return row["cnt"] if row else 0

    def _row_to_instance(self, row) -> Model:
        """Convert a database row (sqlite3.Row) into a model instance.

        Applies each field's ``from_db`` converter so values come back as
        proper Python types (e.g. INTEGER 0/1 -> bool).
        """
        data: Dict[str, Any] = {}
        for key in row.keys():
            value = row[key]
            if key in self.model._fields:
                field = self.model._fields[key]
                data[key] = field.from_db(value)
            else:
                data[key] = value
        return self.model(**data)