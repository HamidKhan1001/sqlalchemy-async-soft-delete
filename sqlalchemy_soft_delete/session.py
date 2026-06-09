"""
AsyncSoftDeleteSession

A subclass of SQLAlchemy's AsyncSession that registers a do_orm_execute
event listener to inject soft-delete filtering at the ORM compilation layer.

How it works (SQLAlchemy 2.0 internals):
  - Every ORM SELECT passes through Session._execute_crud / do_orm_execute.
  - We listen to that hook and call with_loader_criteria() to append
    "WHERE deleted_at IS NULL" to every entity that inherits SoftDeleteMixin.
  - with_loader_criteria() works at the loader level, so it applies to:
      • direct queries         select(User)
      • joined eager loads     selectinload(User.posts)
      • lazy loads             user.posts  (triggered on attribute access)
  - The include_deleted execution option suppresses the filter entirely.
  - The deleted_only execution option further narrows to IS NOT NULL records.

This is the correct FAANG-level approach — NOT overriding __init_subclass__
or adding .filter() calls manually, which would miss relationship loads.
"""
from typing import Any, Optional, Type

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, with_loader_criteria

from sqlalchemy_soft_delete.mixin import SoftDeleteMixin


def _register_soft_delete_event(session_class: Type[Session]) -> None:
    """
    Attach the do_orm_execute listener to a session class.
    Safe to call multiple times — SQLAlchemy deduplicates identical listeners.
    """

    @event.listens_for(session_class, "do_orm_execute")
    def _soft_delete_filter(execute_state) -> None:
        if not execute_state.is_select:
            return

        opts = execute_state.execution_options
        if opts.get("include_deleted", False):
            # include_deleted=True: bypass filter
            if opts.get("deleted_only", False):
                # Narrow to only soft-deleted rows
                execute_state.statement = execute_state.statement.options(
                    with_loader_criteria(
                        SoftDeleteMixin,
                        lambda cls: cls.deleted_at.isnot(None),
                        include_aliases=True,
                    )
                )
            return

        # Default path: exclude all soft-deleted rows
        execute_state.statement = execute_state.statement.options(
            with_loader_criteria(
                SoftDeleteMixin,
                lambda cls: cls.deleted_at.is_(None),
                include_aliases=True,
            )
        )


class AsyncSoftDeleteSession(AsyncSession):
    """
    Drop-in AsyncSession replacement that automatically filters soft-deleted
    records from every ORM SELECT.

    Usage:
        engine = create_async_engine(DATABASE_URL)
        async_session = async_sessionmaker(engine, class_=AsyncSoftDeleteSession)

        async with async_session() as session:
            users = (await session.execute(select(User))).scalars().all()
            # ↑ deleted users are invisible

            all_users = (
                await session.execute(include_deleted(select(User)))
            ).scalars().all()
            # ↑ all users including deleted

        # Convenience helpers on the session:
        await session.soft_delete(user)
        await session.restore(user)
    """

    async def soft_delete(self, instance: SoftDeleteMixin, *, flush: bool = True) -> None:
        instance.soft_delete()
        if flush:
            await self.flush()

    async def restore(self, instance: SoftDeleteMixin, *, flush: bool = True) -> None:
        instance.restore()
        if flush:
            await self.flush()


# Register the event on the sync layer that backs AsyncSession
_register_soft_delete_event(AsyncSoftDeleteSession.sync_session_class)


def make_soft_delete_session(
    database_url: str,
    engine_kwargs: Optional[dict[str, Any]] = None,
) -> async_sessionmaker[AsyncSoftDeleteSession]:
    """
    Factory: create an engine + return a ready-to-use session maker.

    Example:
        async_session = make_soft_delete_session("sqlite+aiosqlite:///./app.db")
        async with async_session() as session:
            ...
    """
    engine = create_async_engine(database_url, **(engine_kwargs or {}))
    return async_sessionmaker(engine, class_=AsyncSoftDeleteSession, expire_on_commit=False)
