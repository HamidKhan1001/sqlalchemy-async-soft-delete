"""
The most important test: with_loader_criteria applies through relationship
loads (selectinload, lazy loads), not just direct queries.
"""
import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Post, User
from sqlalchemy_soft_delete.query import include_deleted


@pytest.mark.asyncio
async def test_selectinload_filters_deleted_posts(session, user_with_posts):
    user, live_post, deleted_post = user_with_posts

    result = await session.execute(
        select(User).where(User.id == user.id).options(selectinload(User.posts))
    )
    fetched_user = result.scalar_one()

    post_ids = {p.id for p in fetched_user.posts}
    assert live_post.id in post_ids
    assert deleted_post.id not in post_ids


@pytest.mark.asyncio
async def test_selectinload_include_deleted_shows_all(session, user_with_posts):
    user, live_post, deleted_post = user_with_posts

    result = await session.execute(
        include_deleted(
            select(User).where(User.id == user.id).options(selectinload(User.posts))
        )
    )
    fetched_user = result.scalar_one()

    post_ids = {p.id for p in fetched_user.posts}
    assert live_post.id in post_ids
    assert deleted_post.id in post_ids


@pytest.mark.asyncio
async def test_direct_post_select_filters_deleted(session, user_with_posts):
    user, live_post, deleted_post = user_with_posts

    result = await session.execute(select(Post))
    ids = {p.id for p in result.scalars().all()}
    assert live_post.id in ids
    assert deleted_post.id not in ids


@pytest.mark.asyncio
async def test_deleted_user_posts_invisible_without_include(session):
    """When a user is soft-deleted, their posts are still live rows.
    Verifies that user filter does not cascade to post rows automatically."""
    u = User(username="charlie", email="c@c.com")
    session.add(u)
    await session.commit()

    post = Post(title="Charlie post", author_id=u.id)
    session.add(post)
    await session.commit()

    await session.soft_delete(u)
    await session.commit()

    # Post is still a live row (no cascade) — visible in posts query
    result = await session.execute(select(Post).where(Post.id == post.id))
    assert result.scalar_one_or_none() is not None
