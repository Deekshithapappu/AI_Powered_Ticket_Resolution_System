import pytest
import pytest_asyncio
import asyncio
import os
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.database.base import Base
from app.database.session import get_db
from app.core.config import settings

# Use a test-specific SQLite database
TEST_DB_URL = "sqlite+aiosqlite:///./test_temp.db"

# Create async engine for test database
test_engine = create_async_engine(
    TEST_DB_URL, 
    connect_args={"check_same_thread": False}
)
TestSessionLocal = async_sessionmaker(
    bind=test_engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_database():
    """Initializes a clean test database structure and removes it after test run."""
    # Ensure any previous database file is deleted
    if os.path.exists("./test_temp.db"):
        os.remove("./test_temp.db")
        
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    # Seed lookup values and default users in test database
    from app.database.init_db import init_db
    async with TestSessionLocal() as session:
        await init_db(session)
        
    yield
    
    await test_engine.dispose()
    # Cleanup DB file
    if os.path.exists("./test_temp.db"):
        try:
            os.remove("./test_temp.db")
        except Exception:
            pass

@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    """Provides a transactional database session for tests, rolling back changes at the end."""
    async with TestSessionLocal() as session:
        # Override get_db dependency during test execution
        async def override_get_db():
            try:
                yield session
            finally:
                pass
                
        app.dependency_overrides[get_db] = override_get_db
        yield session
        await session.rollback()
        
    # Reset override
    app.dependency_overrides.pop(get_db, None)

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Provides an asynchronous HTTP test client executing against the FastAPI app."""
    # Use lifespan context manager during tests
    async with AsyncClient(
        transport=ASGITransport(app=app), 
        base_url="http://testserver"
    ) as ac:
        yield ac
