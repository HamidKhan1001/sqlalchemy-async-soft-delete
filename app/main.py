import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import engine
from app.models import Base
from app.routers import posts, users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="SQLAlchemy Async Soft Delete",
    description=(
        "Plug-and-play soft-delete mixin using SQLAlchemy 2.0 do_orm_execute events "
        "and with_loader_criteria for transparent, relationship-aware filtering."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(users.router)
app.include_router(posts.router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}
