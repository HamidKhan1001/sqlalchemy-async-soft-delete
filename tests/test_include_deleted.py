"""
Tests for the include_deleted() and with_deleted() query helpers.
"""
import pytest
from sqlalchemy import select

from app.models import User
from sqlalchemy_soft_delete.query import include_deleted, with_deleted


@pytest.mark.asyncio
async def test_include_deleted_returns_all(session, user, deleted_user):
    result = await session.execute(include_deleted(select(User)))
    all_users = result.scalars().all()
    ids = {u.id for u in all_users}
    assert user.id in ids
    assert deleted_user.id in ids


@pytest.mark.asyncio
async def test_with_deleted_returns_only_deleted(session, user, deleted_user):
    result = await session.execute(with_deleted(select(User)))
    deleted = result.scalars().all()
    ids = {u.id for u in deleted}
    assert deleted_user.id in ids
    assert user.id not in ids


@pytest.mark.asyncio
async def test_include_deleted_execution_option_directly(session, user, deleted_user):
    stmt = select(User).execution_options(include_deleted=True)
    result = await session.execute(stmt)
    ids = {u.id for u in result.scalars().all()}
    assert deleted_user.id in ids


@pytest.mark.asyncio
async def test_include_deleted_with_where_filter(session, user, deleted_user):
    result = await session.execute(
        include_deleted(select(User).where(User.id == deleted_user.id))
    )
    found = result.scalar_one_or_none()
    assert found is not None
    assert found.id == deleted_user.id


@pytest.mark.asyncio
async def test_with_deleted_count(session, user, deleted_user):
    from sqlalchemy import func
    result = await session.execute(
        with_deleted(select(func.count()).select_from(User))
    )
    assert result.scalar() == 1
