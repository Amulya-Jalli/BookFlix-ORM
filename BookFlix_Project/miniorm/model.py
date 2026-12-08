"""Model base class for MiniORM.

Subclasses declare fields as class attributes::

    class Student(Model):
        name = StringField(max_length=100)
        age = IntegerField()
        is_active = BooleanField(default=True)

Each instance represents one row in the database table.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TYPE_CHECKING, TypeVar
from .connection import db
from .fields import Field
from .metaclass import ModelMeta
from .exceptions import ValidationError, RecordNotFound

if TYPE_CHECKING:
    from .query import QuerySet

T = TypeVar("T", bound="Model")


class Model(metaclass=ModelMeta):
    """Base class for all ORM models.

    Import ModelMeta separately is not required; it is wired here as the
    metaclass so field collection happens automatically at class creation.
    """

    _fields: Dict[str, Field] = {}
    _table_name: str = ""
    _primary_key: Optional[str] = None

    def __init__(self, **kwargs):
        for field_name, field in self._fields.items():
            value = kwargs.get(field_name, field.default)
            setattr(self, field_name, value)
        # Track the primary key value separately
        self._pk_value: Any = kwargs.get(self._primary_key) if self._primary_key else None

    def __repr__(self) -> str:
        pk = f"{self._primary_key}={self._pk_value}" if self._primary_key else ""
        return f"<{self.__class__.__name__} {pk}>"

    def to_dict(self) -> Dict[str, Any]:
        """Convert the model instance to a plain dictionary."""
        data: Dict[str, Any] = {}
        for fname in self._fields:
            data[fname] = getattr(self, fname, None)
        if self._primary_key:
            data[self._primary_key] = self._pk_value
        return data

    def _validate_fields(self) -> None:
        """Run validation on every field and store cleaned values back."""
        for fname, field in self._fields.items():
            value = getattr(self, fname, None)
            cleaned = field.validate(value)
            setattr(self, fname, cleaned)

    def save(self) -> "Model":
        """Insert or update the record in the database.

        If the primary key is unset, performs an INSERT. Otherwise performs an
        UPDATE on the existing row.
        """
        self._validate_fields()

        if self._pk_value is None:
            return self._insert()
        return self._update()

    def _insert(self) -> "Model":
        columns: List[str] = []
        values: List[Any] = []
        for fname, field in self._fields.items():
            # Skip auto primary key on insert (SQLite assigns it)
            if fname == self._primary_key and self._pk_value is None:
                continue
            columns.append(fname)
            values.append(field.to_db(getattr(self, fname, None)))

        placeholders = ", ".join(["?"] * len(values))
        sql = f"INSERT INTO {self._table_name} ({', '.join(columns)}) VALUES ({placeholders})"
        cur = db.execute(sql, tuple(values))

        if self._primary_key and self._pk_value is None:
            self._pk_value = cur.lastrowid
            setattr(self, self._primary_key, self._pk_value)
        return self

    def _update(self) -> "Model":
        assignments: List[str] = []
        values: List[Any] = []
        for fname, field in self._fields.items():
            if fname == self._primary_key:
                continue
            assignments.append(f"{fname} = ?")
            values.append(field.to_db(getattr(self, fname, None)))

        values.append(self._pk_value)
        sql = f"UPDATE {self._table_name} SET {', '.join(assignments)} WHERE {self._primary_key} = ?"
        db.execute(sql, tuple(values))
        return self

    def delete(self) -> None:
        """Delete this record from the database."""
        if self._pk_value is None:
            return
        sql = f"DELETE FROM {self._table_name} WHERE {self._primary_key} = ?"
        db.execute(sql, (self._pk_value,))
        self._pk_value = None

    # ------------------------------------------------------------------
    # Class methods (CRUD & querying)
    # ------------------------------------------------------------------

    @classmethod
    def create(cls: Type[T], **kwargs) -> T:
        """Create and save a new record in one step."""
        instance = cls(**kwargs)
        instance.save()
        return instance

    @classmethod
    def all(cls: Type[T]) -> List[T]:
        """Fetch all records from the table."""
        from .query import QuerySet

        return QuerySet(cls).all()

    @classmethod
    def filter(cls: Type[T], **kwargs) -> QuerySet:
        """Return a QuerySet that can be further chained or executed.

        Supports lookups: ``field__exact``, ``field__gte``, ``field__lte``,
        ``field__gt``, ``field__lt``, ``field__contains``.
        """
        from .query import QuerySet

        return QuerySet(cls).filter(**kwargs)

    @classmethod
    def get(cls: Type[T], **kwargs) -> T:
        """Fetch a single record matching the criteria.

        Raises RecordNotFound if no match is found.
        """
        results = cls.filter(**kwargs).limit(1).all()
        if not results:
            raise RecordNotFound(f"{cls.__name__} matching {kwargs} not found.")
        return results[0]

    @classmethod
    def count(cls: Type[T]) -> int:
        """Count all records in the table."""
        from .query import QuerySet

        return QuerySet(cls).count()

    @classmethod
    def bulk_create(cls: Type[T], objects: List[dict]) -> List[T]:
        """Create multiple records from a list of field dictionaries."""
        instances = [cls(**data) for data in objects]
        for inst in instances:
            inst.save()
        return instances