import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app import repository as repo
from app.models import Severity, Status


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        c._session_factory = TestingSessionLocal
        yield c
    app.dependency_overrides.clear()


def _seed_one(client):
    db = client._session_factory()
    category = repo.create_category(db, "Missing MFA")
    repo.create_item(
        db,
        title="No MFA on admin console",
        category_id=category.id,
        owner="Security",
        severity=Severity.HIGH,
        status=Status.OPEN,
    )
    db.close()


def test_list_page_renders_items(client):
    _seed_one(client)
    response = client.get("/")
    assert response.status_code == 200
    assert "No MFA on admin console" in response.text
    assert "Missing MFA" in response.text
