import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.models import Base, Post, User
from sqlalchemy_soft_delete.session import AsyncSoftDeleteSession

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine):
    factory = async_sessionmaker(
        engine,
        class_=AsyncSoftDeleteSession,
        expire_on_commit=False,
    )
    async with factory() as s:
        yield s


@pytest_asyncio.fixture
async def user(session):
    u = User(username="alice", email="alice@example.com")
    session.add(u)
    await session.commit()
    await session.refresh(u)
    return u


@pytest_asyncio.fixture
async def deleted_user(session):
    u = User(username="bob", email="bob@example.com")
    session.add(u)
    await session.commit()
    await session.soft_delete(u)
    await session.commit()
    return u


@pytest_asyncio.fixture
async def user_with_posts(session, user):
    p1 = Post(title="Live post", body="content", author_id=user.id)
    p2 = Post(title="Deleted post", body="content", author_id=user.id)
    session.add_all([p1, p2])
    await session.commit()
    await session.refresh(p1)
    await session.refresh(p2)
    await session.soft_delete(p2)
    await session.commit()
    return user, p1, p2
