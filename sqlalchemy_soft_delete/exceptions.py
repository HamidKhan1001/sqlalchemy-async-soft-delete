class SoftDeleteError(Exception):
    """Base for all soft-delete plugin errors."""


class AlreadyDeletedException(SoftDeleteError):
    """Raised when soft_delete() is called on an already-deleted record."""


class NotDeletedException(SoftDeleteError):
    """Raised when restore() is called on a live record."""
