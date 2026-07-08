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


def test_new_item_form_renders(client):
    _seed_one(client)  # ensures at least one category exists
    response = client.get("/items/new")
    assert response.status_code == 200
    assert "New security debt item" in response.text


def test_create_item_via_post(client):
    db = client._session_factory()
    category = repo.create_category(db, "Outdated systems")
    category_id = category.id
    db.close()

    response = client.post(
        "/items",
        data={
            "title": "EOL database server",
            "description": "",
            "category_id": str(category_id),
            "severity": "HIGH",
            "status": "OPEN",
            "owner": "DBA team",
            "date_identified": "2025-01-15",
            "review_date": "",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    listing = client.get("/")
    assert "EOL database server" in listing.text


def test_edit_form_prefilled(client):
    db = client._session_factory()
    category = repo.create_category(db, "Legacy applications")
    item = repo.create_item(
        db,
        title="Legacy payroll app",
        category_id=category.id,
        owner="Finance",
        severity=Severity.MEDIUM,
        status=Status.OPEN,
    )
    item_id = item.id
    db.close()

    response = client.get(f"/items/{item_id}/edit")
    assert response.status_code == 200
    assert "Legacy payroll app" in response.text


def test_edit_missing_returns_404(client):
    response = client.get("/items/999/edit")
    assert response.status_code == 404


def test_update_item_via_post(client):
    db = client._session_factory()
    category = repo.create_category(db, "Legacy applications")
    item = repo.create_item(
        db,
        title="Old name",
        category_id=category.id,
        owner="Team",
        severity=Severity.LOW,
        status=Status.OPEN,
    )
    item_id, category_id = item.id, category.id
    db.close()

    response = client.post(
        f"/items/{item_id}",
        data={
            "title": "New name",
            "description": "updated",
            "category_id": str(category_id),
            "severity": "CRITICAL",
            "status": "IN_PROGRESS",
            "owner": "New team",
            "date_identified": "2025-02-01",
            "review_date": "",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "New name" in client.get("/").text


def test_delete_item(client):
    db = client._session_factory()
    category = repo.create_category(db, "Outdated systems")
    item = repo.create_item(
        db,
        title="Delete me",
        category_id=category.id,
        owner="Team",
        severity=Severity.LOW,
        status=Status.OPEN,
    )
    item_id = item.id
    db.close()

    response = client.post(f"/items/{item_id}/delete", follow_redirects=False)
    assert response.status_code == 303
    assert "Delete me" not in client.get("/").text


def test_add_and_list_category(client):
    response = client.post(
        "/categories", data={"name": "Unpatched appliances"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "Unpatched appliances" in client.get("/categories").text


def test_list_filters_by_search(client):
    db = client._session_factory()
    category = repo.create_category(db, "Outdated systems")
    repo.create_item(db, title="Old Windows box", category_id=category.id,
                     owner="Infra", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db, title="Expired cert", category_id=category.id,
                     owner="Infra", severity=Severity.LOW, status=Status.OPEN)
    db.close()
    text = client.get("/?search=windows").text
    assert "Old Windows box" in text
    assert "Expired cert" not in text


def test_list_filters_by_severity(client):
    db = client._session_factory()
    category = repo.create_category(db, "Missing MFA")
    repo.create_item(db, title="High item", category_id=category.id,
                     owner="A", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db, title="Low item", category_id=category.id,
                     owner="A", severity=Severity.LOW, status=Status.OPEN)
    db.close()
    text = client.get("/?severity=HIGH").text
    assert "High item" in text
    assert "Low item" not in text


def test_list_shows_overdue_label(client):
    from datetime import date, timedelta
    db = client._session_factory()
    category = repo.create_category(db, "Expired certificates")
    repo.create_item(db, title="Lapsed cert", category_id=category.id,
                     owner="Platform", severity=Severity.HIGH, status=Status.OPEN,
                     review_date=date.today() - timedelta(days=2))
    db.close()
    text = client.get("/").text
    # Assert the specific review-column badge, not the filter-bar "Overdue only" label
    assert 'class="badge-overdue"' in text


def test_edit_page_shows_history(client):
    db = client._session_factory()
    category = repo.create_category(db, "Outdated systems")
    item = repo.create_item(db, title="Old box", category_id=category.id,
                            owner="Infra", severity=Severity.LOW, status=Status.OPEN)
    item_id = item.id
    repo.update_item(db, item_id, status=Status.IN_PROGRESS)
    db.close()
    text = client.get(f"/items/{item_id}/edit").text
    assert "Change history" in text
    assert "OPEN" in text and "IN_PROGRESS" in text


def test_update_with_blank_date_identified_preserves_existing(client):
    from datetime import date
    db = client._session_factory()
    category = repo.create_category(db, "Outdated systems")
    item = repo.create_item(db, title="Keep date", category_id=category.id,
                            owner="A", severity=Severity.LOW, status=Status.OPEN,
                            date_identified=date(2024, 3, 1))
    item_id, category_id = item.id, category.id
    db.close()

    response = client.post(
        f"/items/{item_id}",
        data={"title": "Keep date", "description": "", "category_id": str(category_id),
              "severity": "LOW", "status": "IN_PROGRESS", "owner": "A",
              "date_identified": "", "review_date": ""},
        follow_redirects=False,
    )
    assert response.status_code == 303
    db = client._session_factory()
    refreshed = repo.get_item(db, item_id)
    assert refreshed.date_identified == date(2024, 3, 1)
    db.close()
