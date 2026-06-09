# SQLAlchemy Async Soft Delete

A plug-and-play soft-delete plugin for SQLAlchemy 2.0 async apps. Replaces hard `DELETE` with a `deleted_at` timestamp and injects `WHERE deleted_at IS NULL` transparently into **every ORM SELECT** — including relationship eager and lazy loads — using `do_orm_execute` + `with_loader_criteria`.

## Architecture

```
SELECT query issued
       │
       ▼
Session.do_orm_execute event
  ├─ is SELECT?
  │     └─ NO  → pass through unchanged
  ├─ execution_options["include_deleted"] = True?
  │     ├─ deleted_only=True → inject IS NOT NULL criteria
  │     └─ otherwise         → pass through unchanged
  └─ default path
        └─ with_loader_criteria(SoftDeleteMixin, deleted_at IS NULL)
                  ↓ applies to:
             • direct select(Model)
             • selectinload / joinedload relationship loads
             • lazy attribute access (user.posts)
```

## Why `with_loader_criteria` + `do_orm_execute`?

Naive approaches (overriding `Query`, adding `.filter()` manually) miss relationship loads. `with_loader_criteria` works at the **loader level** — it's injected before compilation and applies to every query the ORM issues on your behalf, including those triggered by `selectinload(User.posts)` or accessing `user.posts` lazily.

## Quick Start

```python
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy_soft_delete import AsyncSoftDeleteSession, SoftDeleteMixin

# 1. Add the mixin to your model
class User(Base, SoftDeleteMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100))

# 2. Use AsyncSoftDeleteSession
engine = create_async_engine("sqlite+aiosqlite:///./app.db")
async_session = async_sessionmaker(engine, class_=AsyncSoftDeleteSession)

async with async_session() as session:
    # Soft-delete (sets deleted_at, no DB row removed)
    user = await session.get(User, 1)
    await session.soft_delete(user)
    await session.commit()

    # Normal query — deleted users invisible
    result = await session.execute(select(User))          # ← IS NULL injected

    # Admin query — see everything
    from sqlalchemy_soft_delete import include_deleted
    result = await session.execute(include_deleted(select(User)))

    # Recycle-bin — only deleted
    from sqlalchemy_soft_delete import with_deleted
    result = await session.execute(with_deleted(select(User)))

    # Restore
    deleted_user = result.scalar_one()
    await session.restore(deleted_user)
    await session.commit()
```

## API Reference

### `SoftDeleteMixin`

| Member | Type | Description |
|---|---|---|
| `deleted_at` | `DateTime` (nullable) | `NULL` = live, timestamp = deleted |
| `is_deleted` | property | `bool` |
| `soft_delete()` | method | Stamps `deleted_at`. Raises `AlreadyDeletedException` |
| `restore()` | method | Clears `deleted_at`. Raises `NotDeletedException` |
| `alive_filter()` | classmethod | `deleted_at IS NULL` expression |
| `deleted_filter()` | classmethod | `deleted_at IS NOT NULL` expression |

### `AsyncSoftDeleteSession`

Extends `AsyncSession` with:

| Method | Description |
|---|---|
| `soft_delete(obj, flush=True)` | Calls `obj.soft_delete()`, optionally flushes |
| `restore(obj, flush=True)` | Calls `obj.restore()`, optionally flushes |

### Query helpers

```python
include_deleted(stmt)  # show all records (live + deleted)
with_deleted(stmt)     # show only deleted records
```

## Running Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## FAANG Signal

- **`do_orm_execute` event**: correct hook — fires for all ORM SELECTs including relationship loads, lazy attributes, and count queries
- **`with_loader_criteria`**: filter injected at the loader level, not at query string level — impossible to accidentally bypass with `.all()` or `.first()`
- **`include_aliases=True`**: filter applies even when the model is aliased (used in self-joins and CTEs)
- **`deleted_at` index**: `index=True` on the column — essential at scale since every live query hits this in the WHERE clause
- **Execution options, not global state**: `include_deleted` is per-statement, not a session-level toggle — safe under concurrent async requests sharing a session
