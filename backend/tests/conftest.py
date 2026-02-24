import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db.session import get_db
from app.main import app
from app.models import Base  # triggers all model registrations
from app.models.account import Account
from app.services.failback import failback_controller
from app.services.failover import failover_controller

# In-memory SQLite for tests — no external DB required
TEST_DATABASE_URL = "sqlite+aiosqlite://"

engine_test = create_async_engine(TEST_DATABASE_URL, echo=False)
async_session_test = async_sessionmaker(engine_test, class_=AsyncSession, expire_on_commit=False)

# Force mock provider in tests
settings.use_mock_provider = True

# Wire failover and failback controllers to use test session factory
failover_controller.set_session_factory(async_session_test)
failback_controller.set_session_factory(async_session_test)


@pytest.fixture(scope="session", autouse=True)
async def setup_database():
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine_test.dispose()


@pytest.fixture(autouse=True)
async def _clean_tables():
    """Truncate all tables between tests for isolation."""
    yield
    async with engine_test.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest.fixture
async def db_session():
    async with async_session_test() as session:
        yield session


@pytest.fixture
async def client(db_session: AsyncSession):
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    """Create a test account."""
    acct = Account(
        name="Test Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct
