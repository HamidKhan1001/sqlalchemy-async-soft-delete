from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import User
from app.schemas import UserCreate, UserOut
from sqlalchemy_soft_delete.query import include_deleted, with_deleted
from sqlalchemy_soft_delete.exceptions import AlreadyDeletedException, NotDeletedException

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", response_model=UserOut, status_code=201)
async def create_user(payload: UserCreate, session: AsyncSession = Depends(get_session)):
    user = User(**payload.model_dump())
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@router.get("", response_model=List[UserOut])
async def list_users(session: AsyncSession = Depends(get_session)):
    """Returns only live (non-deleted) users — automatic filter applied."""
    result = await session.execute(select(User))
    return result.scalars().all()


@router.get("/all", response_model=List[UserOut])
async def list_all_users(session: AsyncSession = Depends(get_session)):
    """Admin: returns all users including soft-deleted."""
    result = await session.execute(include_deleted(select(User)))
    return result.scalars().all()


@router.get("/deleted", response_model=List[UserOut])
async def list_deleted_users(session: AsyncSession = Depends(get_session)):
    """Admin recycle-bin: only soft-deleted users."""
    result = await session.execute(with_deleted(select(User)))
    return result.scalars().all()


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: int, session: AsyncSession = Depends(get_session)):
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found or has been deleted.")
    return user


@router.delete("/{user_id}", status_code=204)
async def soft_delete_user(user_id: int, session: AsyncSession = Depends(get_session)):
    """Soft-delete: sets deleted_at, never removes the row."""
    # Use include_deleted so we can distinguish 404 (never existed) from 409 (already deleted)
    result = await session.execute(
        include_deleted(select(User).where(User.id == user_id))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    try:
        await session.soft_delete(user)
        await session.commit()
    except AlreadyDeletedException:
        raise HTTPException(status_code=409, detail="User is already deleted.")


@router.post("/{user_id}/restore", response_model=UserOut)
async def restore_user(user_id: int, session: AsyncSession = Depends(get_session)):
    """Restore a soft-deleted user."""
    result = await session.execute(
        include_deleted(select(User).where(User.id == user_id))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    try:
        await session.restore(user)
        await session.commit()
    except NotDeletedException:
        raise HTTPException(status_code=409, detail="User is not deleted.")
    return user
