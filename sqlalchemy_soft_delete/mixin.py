"""
SoftDeleteMixin

Drop this into any SQLAlchemy 2.0 declarative model to get:

  - deleted_at: DateTime column (NULL = alive, timestamp = dead)
  - soft_delete()  — stamps deleted_at, does NOT flush/commit
  - restore()      — clears deleted_at
  - is_deleted     — property
  - class-level filter helpers: alive_filter(), deleted_filter()

The actual query-level filtering (WHERE deleted_at IS NULL) is injected
by the session event in session.py — this mixin is just the data contract.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, inspect
from sqlalchemy.orm import Mapped, mapped_column

from sqlalchemy_soft_delete.exceptions import AlreadyDeletedException, NotDeletedException


class SoftDeleteMixin:
    """
    Mixin for SQLAlchemy 2.0 declarative models.

    Add to any model class:
        class User(Base, SoftDeleteMixin): ...
    """

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        index=True,           # index speeds up the IS NULL filter at scale
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        """Mark this instance as deleted. Caller must flush/commit the session."""
        if self.is_deleted:
            raise AlreadyDeletedException(
                f"{self.__class__.__name__} pk={self._pk_value()} is already deleted."
            )
        self.deleted_at = datetime.now(timezone.utc)

    def restore(self) -> None:
        """Un-delete this instance. Caller must flush/commit the session."""
        if not self.is_deleted:
            raise NotDeletedException(
                f"{self.__class__.__name__} pk={self._pk_value()} is not deleted."
            )
        self.deleted_at = None

    # ------------------------------------------------------------------ #
    # Class-level filter expressions (for manual query construction)
    # ------------------------------------------------------------------ #

    @classmethod
    def alive_filter(cls):
        """WHERE deleted_at IS NULL"""
        return cls.deleted_at.is_(None)

    @classmethod
    def deleted_filter(cls):
        """WHERE deleted_at IS NOT NULL"""
        return cls.deleted_at.isnot(None)

    # ------------------------------------------------------------------ #
    # Internal
    # ------------------------------------------------------------------ #

    def _pk_value(self):
        mapper = inspect(self.__class__)
        pk_cols = mapper.primary_key
        return tuple(getattr(self, col.key) for col in pk_cols)
