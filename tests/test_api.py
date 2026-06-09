"""FastAPI endpoint integration tests using the real async session stack."""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.main import app
from app.database import get_session
from app.models import Base
from sqlalchemy_soft_delete.session import AsyncSoftDeleteSession

TEST_DB = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    eng = create_async_engine(TEST_DB)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(eng, class_=AsyncSoftDeleteSession, expire_on_commit=False)

    async def override():
        async with factory() as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield
    app.dependency_overrides.clear()
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_create_and_list_user(client):
    resp = await client.post("/users", json={"username": "alice", "email": "alice@x.com"})
    assert resp.status_code == 201

    resp = await client.get("/users")
    assert len(resp.json()) == 1


@pytest.mark.asyncio
async def test_soft_delete_removes_from_list(client):
    resp = await client.post("/users", json={"username": "bob", "email": "bob@x.com"})
    user_id = resp.json()["id"]

    await client.delete(f"/users/{user_id}")

    resp = await client.get("/users")
    assert all(u["id"] != user_id for u in resp.json())


@pytest.mark.asyncio
async def test_admin_list_all_includes_deleted(client):
    resp = await client.post("/users", json={"username": "carol", "email": "carol@x.com"})
    user_id = resp.json()["id"]
    await client.delete(f"/users/{user_id}")

    resp = await client.get("/users/all")
    assert any(u["id"] == user_id for u in resp.json())


@pytest.mark.asyncio
async def test_admin_list_deleted_only(client):
    r1 = await client.post("/users", json={"username": "dave", "email": "dave@x.com"})
    r2 = await client.post("/users", json={"username": "eve", "email": "eve@x.com"})
    await client.delete(f"/users/{r1.json()['id']}")

    resp = await client.get("/users/deleted")
    ids = [u["id"] for u in resp.json()]
    assert r1.json()["id"] in ids
    assert r2.json()["id"] not in ids


@pytest.mark.asyncio
async def test_restore_user(client):
    resp = await client.post("/users", json={"username": "frank", "email": "frank@x.com"})
    user_id = resp.json()["id"]
    await client.delete(f"/users/{user_id}")

    resp = await client.post(f"/users/{user_id}/restore")
    assert resp.status_code == 200
    assert resp.json()["deleted_at"] is None

    resp = await client.get("/users")
    assert any(u["id"] == user_id for u in resp.json())


@pytest.mark.asyncio
async def test_double_delete_returns_409(client):
    resp = await client.post("/users", json={"username": "grace", "email": "grace@x.com"})
    user_id = resp.json()["id"]
    await client.delete(f"/users/{user_id}")

    resp = await client.delete(f"/users/{user_id}")
    assert resp.status_code == 409
