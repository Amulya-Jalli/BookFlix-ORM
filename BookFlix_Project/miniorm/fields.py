"""Custom field definitions for MiniORM models.

Each field knows its SQLite column type, validation rules, and how to convert
values between Python and the database.
"""

from typing import Any, Optional
from .exceptions import ValidationError


class Field:
    """Base class for all model fields.

    Attributes:
        column_type: SQLite type string (e.g. "INTEGER", "TEXT").
        null: Whether NULL is allowed.
        default: Default value if none is provided.
        primary_key: Whether this field is the primary key.
        name: The attribute/column name, set by the metaclass.
    """

    def __init__(
        self,
        column_type: str = "TEXT",
        null: bool = True,
        default: Any = None,
        primary_key: bool = False,
    ):
        self.column_type = column_type
        self.null = null
        self.default = default
        self.primary_key = primary_key
        self.name: Optional[str] = None

    def validate(self, value: Any) -> Any:
        """Validate and return a cleaned value (or raise ValidationError)."""
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        return value

    def to_db(self, value: Any) -> Any:
        """Convert a Python value to a database-compatible value."""
        return value

    def from_db(self, value: Any) -> Any:
        """Convert a database value to a Python value."""
        return value


class IntegerField(Field):
    """Integer field."""

    def __init__(self, null: bool = True, default: Any = None, primary_key: bool = False):
        super().__init__(
            column_type="INTEGER",
            null=null,
            default=default,
            primary_key=primary_key,
        )

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValidationError(f"Field '{self.name}' must be an integer.")
        return value


class StringField(Field):
    """Fixed-length string field."""

    def __init__(
        self,
        max_length: int = 255,
        null: bool = True,
        default: Any = None,
        primary_key: bool = False,
    ):
        self.max_length = max_length
        super().__init__(
            column_type=f"VARCHAR({max_length})",
            null=null,
            default=default,
            primary_key=primary_key,
        )

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, str):
            raise ValidationError(f"Field '{self.name}' must be a string.")
        if len(value) > self.max_length:
            raise ValidationError(
                f"Field '{self.name}' exceeds max length of {self.max_length}."
            )
        return value


class TextField(Field):
    """Unlimited-length text field."""

    def __init__(self, null: bool = True, default: Any = None):
        super().__init__(column_type="TEXT", null=null, default=default)

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, str):
            raise ValidationError(f"Field '{self.name}' must be a string.")
        return value


class BinaryField(Field):
    """Binary field for SQLite BLOB values."""

    def __init__(self, null: bool = True, default: Any = None):
        super().__init__(column_type="BLOB", null=null, default=default)

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, bytes):
            raise ValidationError(f"Field '{self.name}' must be bytes.")
        return value


class BooleanField(Field):
    """Boolean field (stored as INTEGER 0/1 in SQLite)."""

    def __init__(self, null: bool = True, default: Any = None):
        super().__init__(column_type="INTEGER", null=null, default=default)

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, bool):
            raise ValidationError(f"Field '{self.name}' must be a boolean.")
        return value

    def to_db(self, value: Any) -> int:
        return 1 if value else 0

    def from_db(self, value: Any) -> bool:
        return bool(value)


class ForeignKey(Field):
    """Foreign key field referencing another model's primary key.

    ``to`` is the target model class name as a string (e.g. "Course").
    """

    def __init__(self, to: str, null: bool = True, default: Any = None):
        self.to = to
        super().__init__(column_type="INTEGER", null=null, default=default)

    def validate(self, value: Any) -> Any:
        if value is None:
            if not self.null:
                raise ValidationError(f"Field '{self.name}' cannot be NULL.")
            return self.default
        if not isinstance(value, int):
            raise ValidationError(
                f"Field '{self.name}' must be an integer (primary key of {self.to})."
            )
        return value