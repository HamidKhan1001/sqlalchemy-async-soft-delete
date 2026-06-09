from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_session
from app.models import Post, User
from app.schemas import PostCreate, PostOut
from sqlalchemy_soft_delete.query import include_deleted

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.post("", response_model=PostOut, status_code=201)
async def create_post(payload: PostCreate, session: AsyncSession = Depends(get_session)):
    post = Post(**payload.model_dump())
    session.add(post)
    await session.commit()
    await session.refresh(post)
    return post


@router.get("", response_model=List[PostOut])
async def list_posts(session: AsyncSession = Depends(get_session)):
    """Live posts only — soft-deleted posts are invisible."""
    result = await session.execute(select(Post))
    return result.scalars().all()


@router.get("/by-user/{user_id}", response_model=List[PostOut])
async def posts_by_user(user_id: int, session: AsyncSession = Depends(get_session)):
    """
    Live posts for a user — demonstrates that the filter is applied even
    through relationship-level eager loads.
    """
    result = await session.execute(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.posts))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return user.posts


@router.delete("/{post_id}", status_code=204)
async def soft_delete_post(post_id: int, session: AsyncSession = Depends(get_session)):
    post = await session.get(Post, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    await session.soft_delete(post)
    await session.commit()


@router.post("/{post_id}/restore", response_model=PostOut)
async def restore_post(post_id: int, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        include_deleted(select(Post).where(Post.id == post_id))
    )
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    await session.restore(post)
    await session.commit()
    return post
