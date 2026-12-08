"""Custom exceptions for the MiniORM package."""


class MiniORMError(Exception):
    """Base exception for all MiniORM errors."""


class ValidationError(MiniORMError):
    """Raised when field validation fails."""


class FieldError(MiniORMError):
    """Raised when a field is misconfigured or missing."""


class TableError(MiniORMError):
    """Raised when table creation or schema operations fail."""


class RecordNotFound(MiniORMError):
    """Raised when a requested record does not exist."""


class IntegrityError(MiniORMError):
    """Raised when a database integrity constraint is violated."""