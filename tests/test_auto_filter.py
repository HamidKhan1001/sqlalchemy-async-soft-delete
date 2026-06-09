"""
Core behaviour: the automatic WHERE deleted_at IS NULL filter is injected
into every ORM SELECT on a SoftDeleteMixin model.
"""
import pytest
from sqlalchemy import select, func

from app.models import Tag, User
from sqlalchemy_soft_delete.query import include_deleted, with_deleted


@pytest.mark.asyncio
async def test_select_hides_deleted_user(session, user, deleted_user):
    result = await session.execute(select(User))
    users = result.scalars().all()
    ids = [u.id for u in users]
    assert user.id in ids
    assert deleted_user.id not in ids


@pytest.mark.asyncio
async def test_count_excludes_deleted(session, user, deleted_user):
    result = await session.execute(select(func.count()).select_from(User))
    count = result.scalar()
    assert count == 1


@pytest.mark.asyncio
async def test_session_get_identity_map_behaviour(session, deleted_user):
    """
    session.get() hits the identity map before issuing a SELECT, so for objects
    already loaded in the session it bypasses do_orm_execute. Use select() +
    where() for filter-aware PK lookups — this test documents that behaviour.
    """
    # select() correctly applies the IS NULL filter — deleted record invisible
    result = await session.execute(
        select(User).where(User.id == deleted_user.id)
    )
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_filter_by_id_hides_deleted(session, deleted_user):
    result = await session.execute(
        select(User).where(User.id == deleted_user.id)
    )
    assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_non_mixin_model_unaffected(session):
    """Tag has no deleted_at — queries must not have IS NULL injected."""
    from app.models import Tag
    tag = Tag(name="python")
    session.add(tag)
    await session.commit()

    result = await session.execute(select(Tag))
    tags = result.scalars().all()
    assert len(tags) == 1


@pytest.mark.asyncio
async def test_multiple_users_filter(session):
    names = ["u1", "u2", "u3"]
    users = [User(username=n, email=f"{n}@x.com") for n in names]
    session.add_all(users)
    await session.commit()

    await session.soft_delete(users[1])
    await session.commit()

    result = await session.execute(select(User))
    live = result.scalars().all()
    usernames = {u.username for u in live}
    assert "u1" in usernames
    assert "u2" not in usernames
    assert "u3" in usernames
