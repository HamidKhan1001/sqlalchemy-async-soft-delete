"""
Query helpers for bypassing the automatic soft-delete filter.

Two usage styles are supported:

1. Execution option on the statement (preferred):

    stmt = select(User).execution_options(include_deleted=True)
    result = await session.execute(stmt)

2. Convenience wrapper (same thing, more readable):

    stmt = include_deleted(select(User))
    result = await session.execute(stmt)

    # or with a filter on deleted-only rows:
    stmt = with_deleted(select(User))
    result = await session.execute(stmt)
"""
from sqlalchemy import Select


def include_deleted(stmt: Select) -> Select:
    """
    Return the statement with all soft-deleted records visible.
    The automatic WHERE deleted_at IS NULL filter is suppressed.
    """
    return stmt.execution_options(include_deleted=True)


def with_deleted(stmt: Select) -> Select:
    """
    Return only soft-deleted records (deleted_at IS NOT NULL).
    Useful for admin recycle-bin views.
    """
    return stmt.execution_options(include_deleted=True, deleted_only=True)
