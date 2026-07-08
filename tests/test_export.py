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
    engine = create_engine("sqlite:///:memory:",
                           connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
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


def _seed(client):
    db = client._session_factory()
    category = repo.create_category(db, "Missing MFA")
    repo.create_item(db, title="High gap", category_id=category.id,
                     owner="Sec", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db, title="Low gap", category_id=category.id,
                     owner="Sec", severity=Severity.LOW, status=Status.OPEN)
    db.close()


def test_export_returns_csv(client):
    _seed(client)
    response = client.get("/export.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    body = response.text
    assert "Title" in body.splitlines()[0]
    assert "High gap" in body
    assert "Low gap" in body


def test_export_respects_filter(client):
    _seed(client)
    body = client.get("/export.csv?severity=HIGH").text
    assert "High gap" in body
    assert "Low gap" not in body
