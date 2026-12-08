"""Automatic table creation for MiniORM models.

Generates ``CREATE TABLE IF NOT EXISTS`` statements from model fields and runs
them against the SQLite connection.
"""

from typing import List, Type
from .connection import db
from .model import Model


def column_sql(field_name: str, field) -> str:
    """Build a single column definition string for a field."""
    parts = [field_name, field.column_type]
    if field.primary_key:
        # INTEGER PRIMARY KEY aliases SQLite's rowid and autoincrements
        parts.append("PRIMARY KEY")
    if not field.null:
        parts.append("NOT NULL")
    return " ".join(parts)


def create_table(model: Type[Model]) -> None:
    """Create the table for a model if it does not already exist."""
    table = model._table_name
    fields = model._fields

    if not fields:
        return

    columns = [column_sql(fname, f) for fname, f in fields.items()]
    sql = f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(columns)})"
    db.execute(sql)


def create_all(models: List[Type[Model]]) -> None:
    """Create tables for all provided models."""
    for model in models:
        create_table(model)