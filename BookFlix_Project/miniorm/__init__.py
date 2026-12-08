"""MiniORM – A custom, beginner-friendly Object Relational Mapper for SQLite.

Public API:
    from miniorm import Model, IntegerField, StringField, db
"""

from .connection import db, Database
from .fields import (
    Field,
    IntegerField,
    StringField,
    TextField,
    BinaryField,
    BooleanField,
    ForeignKey,
)
from .model import Model
from .migrations import create_table, create_all
from .query import QuerySet
from .exceptions import (
    MiniORMError,
    ValidationError,
    FieldError,
    TableError,
    RecordNotFound,
    IntegrityError,
)

__all__ = [
    "db",
    "Database",
    "Field",
    "IntegerField",
    "StringField",
    "TextField",
    "BinaryField",
    "BooleanField",
    "ForeignKey",
    "Model",
    "QuerySet",
    "create_table",
    "create_all",
    "MiniORMError",
    "ValidationError",
    "FieldError",
    "TableError",
    "RecordNotFound",
    "IntegrityError",
]