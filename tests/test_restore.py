"""Tests for soft-delete and restore lifecycle."""
import pytest
from sqlalchemy import select

from app.models import User
from sqlalchemy_soft_delete.exceptions import AlreadyDeletedException, NotDeletedException
from sqlalchemy_soft_delete.query import include_deleted


@pytest.mark.asyncio
async def test_soft_delete_via_session_helper(session, user):
    await session.soft_delete(user)
    await session.commit()

    result = await session.execute(select(User).where(User.id == user.id))
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_soft_delete_sets_timestamp(session, user):
    await session.soft_delete(user)
    await session.commit()

    result = await session.execute(
        include_deleted(select(User).where(User.id == user.id))
    )
    fetched = result.scalar_one()
    assert fetched.deleted_at is not None
    assert fetched.is_deleted is True


@pytest.mark.asyncio
async def test_restore_makes_record_visible_again(session, deleted_user):
    result = await session.execute(
        include_deleted(select(User).where(User.id == deleted_user.id))
    )
    u = result.scalar_one()
    await session.restore(u)
    await session.commit()

    result2 = await session.execute(select(User).where(User.id == deleted_user.id))
    restored = result2.scalar_one_or_none()
    assert restored is not None
    assert restored.deleted_at is None
    assert restored.is_deleted is False


@pytest.mark.asyncio
async def test_double_soft_delete_raises(session, user):
    await session.soft_delete(user)
    with pytest.raises(AlreadyDeletedException):
        await session.soft_delete(user)


@pytest.mark.asyncio
async def test_restore_live_record_raises(session, user):
    with pytest.raises(NotDeletedException):
        await session.restore(user)


@pytest.mark.asyncio
async def test_soft_delete_no_flush(session, user):
    """soft_delete(flush=False) should not auto-flush."""
    await session.soft_delete(user, flush=False)
    # Before commit the object is dirty but DB not written yet
    assert user.is_deleted is True
    await session.commit()
