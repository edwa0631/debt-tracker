from datetime import date

from app import repository as repo
from app.models import Severity, Status


def test_create_and_list_category(db_session):
    repo.create_category(db_session, "Missing MFA")
    repo.create_category(db_session, "Expired certificates")
    names = [c.name for c in repo.list_categories(db_session)]
    assert names == ["Expired certificates", "Missing MFA"]


def test_create_item_sets_defaults(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    item = repo.create_item(
        db_session,
        title="Windows Server 2012 still running",
        category_id=category.id,
        owner="Infra",
        severity=Severity.HIGH,
        status=Status.OPEN,
    )
    assert item.id is not None
    assert item.date_identified == date.today()
    assert item.review_date is None


def test_list_items_orders_by_date_identified(db_session):
    category = repo.create_category(db_session, "Security exceptions")
    repo.create_item(
        db_session,
        title="Newer",
        category_id=category.id,
        owner="A",
        severity=Severity.LOW,
        status=Status.OPEN,
        date_identified=date(2025, 6, 1),
    )
    repo.create_item(
        db_session,
        title="Older",
        category_id=category.id,
        owner="B",
        severity=Severity.LOW,
        status=Status.OPEN,
        date_identified=date(2024, 1, 1),
    )
    titles = [i.title for i in repo.list_items(db_session)]
    assert titles == ["Older", "Newer"]


def test_get_item_returns_none_when_missing(db_session):
    assert repo.get_item(db_session, 999) is None


def test_update_item_changes_fields(db_session):
    category = repo.create_category(db_session, "Legacy applications")
    item = repo.create_item(
        db_session,
        title="Old app",
        category_id=category.id,
        owner="Team A",
        severity=Severity.LOW,
        status=Status.OPEN,
    )
    updated = repo.update_item(
        db_session, item.id, status=Status.IN_PROGRESS, owner="Team B"
    )
    assert updated.status is Status.IN_PROGRESS
    assert updated.owner == "Team B"


def test_update_item_missing_returns_none(db_session):
    assert repo.update_item(db_session, 999, owner="X") is None


def test_delete_item(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    item = repo.create_item(
        db_session,
        title="To delete",
        category_id=category.id,
        owner="Team",
        severity=Severity.LOW,
        status=Status.OPEN,
    )
    assert repo.delete_item(db_session, item.id) is True
    assert repo.get_item(db_session, item.id) is None
    assert repo.delete_item(db_session, item.id) is False
