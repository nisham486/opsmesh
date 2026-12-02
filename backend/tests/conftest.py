"""Pytest fixtures using an isolated SQLite test database."""
import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_opsmesh.db"
os.environ["SYNC_DATABASE_URL"] = "sqlite:///./test_opsmesh.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["SECRET_KEY"] = "pytest-secret-key-opsmesh-32bytes"

from app.core.database import AsyncSessionLocal, Base, async_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_initial_data  # noqa: E402


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    yield
    await async_engine.dispose()
    if os.path.exists("./test_opsmesh.db"):
        try:
            os.remove("./test_opsmesh.db")
        except OSError:
            pass


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
