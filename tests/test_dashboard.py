import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app import repository as repo
from app.models import Severity, Status
from datetime import date, timedelta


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


def test_dashboard_shows_counts_and_overdue(client):
    db = client._session_factory()
    category = repo.create_category(db, "Missing MFA")
    repo.create_item(db, title="Overdue MFA gap", category_id=category.id,
                     owner="Security", severity=Severity.CRITICAL, status=Status.OPEN,
                     review_date=date.today() - timedelta(days=3))
    db.close()

    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Overdue MFA gap" in response.text
    assert "CRITICAL" in response.text
