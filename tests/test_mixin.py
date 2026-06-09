"""Unit tests for SoftDeleteMixin behaviour (no DB needed)."""
import pytest
from datetime import datetime, timezone

from app.models import User
from sqlalchemy_soft_delete.exceptions import AlreadyDeletedException, NotDeletedException


def _make_user(**kwargs) -> User:
    u = User(id=1, username="test", email="t@t.com")
    for k, v in kwargs.items():
        setattr(u, k, v)
    return u


def test_new_user_is_not_deleted():
    u = _make_user()
    assert u.is_deleted is False
    assert u.deleted_at is None


def test_soft_delete_sets_deleted_at():
    u = _make_user()
    u.soft_delete()
    assert u.is_deleted is True
    assert isinstance(u.deleted_at, datetime)


def test_soft_delete_twice_raises():
    u = _make_user()
    u.soft_delete()
    with pytest.raises(AlreadyDeletedException):
        u.soft_delete()


def test_restore_clears_deleted_at():
    u = _make_user(deleted_at=datetime.now(timezone.utc))
    u.restore()
    assert u.is_deleted is False
    assert u.deleted_at is None


def test_restore_on_live_record_raises():
    u = _make_user()
    with pytest.raises(NotDeletedException):
        u.restore()


def test_alive_filter_expression():
    expr = User.alive_filter()
    # Check the expression compiles to an IS NULL clause
    from sqlalchemy.dialects import sqlite
    compiled = str(expr.compile(dialect=sqlite.dialect()))
    assert "IS NULL" in compiled


def test_deleted_filter_expression():
    expr = User.deleted_filter()
    from sqlalchemy.dialects import sqlite
    compiled = str(expr.compile(dialect=sqlite.dialect()))
    assert "IS NOT NULL" in compiled
