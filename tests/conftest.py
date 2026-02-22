from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

# In-memory SQLite database for testing
TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,  # Required so in-memory DB persists across connections
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db() -> Generator[Session, None, None]:
    """Yield a test database session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_database() -> Generator[None, None, None]:
    """Create all tables before each test and drop them after."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client() -> TestClient:
    """Return a TestClient for the app."""
    return TestClient(app)


@pytest.fixture()
def registered_user(client: TestClient) -> dict:
    """Register a user and return the response JSON."""
    response = client.post(
        "/auth/register",
        json={"email": "test@example.com", "password": "strongpassword"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def auth_headers(client: TestClient, registered_user: dict) -> dict[str, str]:
    """Log in and return authorization headers with a Bearer token."""
    response = client.post(
        "/auth/login",
        data={"username": "test@example.com", "password": "strongpassword"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "refresh_token" in data
    token = data["access_token"]
    return {"Authorization": f"Bearer {token}"}
