from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy_soft_delete.session import AsyncSoftDeleteSession

DATABASE_URL = "sqlite+aiosqlite:///./app.db"

engine = create_async_engine(DATABASE_URL, echo=False)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSoftDeleteSession,
    expire_on_commit=False,
)


async def get_session():
    async with async_session() as session:
        yield session
