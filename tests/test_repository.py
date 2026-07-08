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
