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


def test_list_items_search_by_title(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    repo.create_item(db_session, title="Old Windows box", category_id=category.id,
                     owner="Infra", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db_session, title="Expired cert", category_id=category.id,
                     owner="Infra", severity=Severity.LOW, status=Status.OPEN)
    titles = [i.title for i in repo.list_items(db_session, search="windows")]
    assert titles == ["Old Windows box"]


def test_list_items_filter_by_severity_and_owner(db_session):
    category = repo.create_category(db_session, "Missing MFA")
    repo.create_item(db_session, title="A", category_id=category.id,
                     owner="Alice", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db_session, title="B", category_id=category.id,
                     owner="Bob", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db_session, title="C", category_id=category.id,
                     owner="Alice", severity=Severity.LOW, status=Status.OPEN)
    result = repo.list_items(db_session, severity=Severity.HIGH, owner="Alice")
    assert [i.title for i in result] == ["A"]


def test_list_items_overdue_only(db_session):
    from datetime import date, timedelta
    category = repo.create_category(db_session, "Expired certificates")
    repo.create_item(db_session, title="Overdue open", category_id=category.id,
                     owner="X", severity=Severity.HIGH, status=Status.OPEN,
                     review_date=date.today() - timedelta(days=1))
    repo.create_item(db_session, title="Overdue but closed", category_id=category.id,
                     owner="X", severity=Severity.HIGH, status=Status.CLOSED,
                     review_date=date.today() - timedelta(days=1))
    repo.create_item(db_session, title="Future review", category_id=category.id,
                     owner="X", severity=Severity.HIGH, status=Status.OPEN,
                     review_date=date.today() + timedelta(days=5))
    result = repo.list_items(db_session, overdue_only=True)
    assert [i.title for i in result] == ["Overdue open"]


def test_list_owners_distinct_sorted(db_session):
    category = repo.create_category(db_session, "Legacy applications")
    for owner in ["Bob", "Alice", "Bob"]:
        repo.create_item(db_session, title="t", category_id=category.id,
                         owner=owner, severity=Severity.LOW, status=Status.OPEN)
    assert repo.list_owners(db_session) == ["Alice", "Bob"]


def test_count_by_severity(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    for sev in [Severity.HIGH, Severity.HIGH, Severity.LOW]:
        repo.create_item(db_session, title="t", category_id=category.id,
                         owner="A", severity=sev, status=Status.OPEN)
    counts = repo.count_by_severity(db_session)
    assert counts.get(Severity.HIGH) == 2
    assert counts.get(Severity.LOW) == 1


def test_count_by_category_includes_zero(db_session):
    repo.create_category(db_session, "Empty category")
    used = repo.create_category(db_session, "Used category")
    repo.create_item(db_session, title="t", category_id=used.id,
                     owner="A", severity=Severity.LOW, status=Status.OPEN)
    counts = dict(repo.count_by_category(db_session))
    assert counts["Used category"] == 1
    assert counts["Empty category"] == 0


def test_oldest_open_items_excludes_closed(db_session):
    from datetime import date
    category = repo.create_category(db_session, "Legacy applications")
    repo.create_item(db_session, title="Oldest open", category_id=category.id,
                     owner="A", severity=Severity.LOW, status=Status.OPEN,
                     date_identified=date(2023, 1, 1))
    repo.create_item(db_session, title="Old closed", category_id=category.id,
                     owner="A", severity=Severity.LOW, status=Status.CLOSED,
                     date_identified=date(2022, 1, 1))
    result = repo.oldest_open_items(db_session, limit=5)
    assert [i.title for i in result] == ["Oldest open"]


def test_update_logs_status_change(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    item = repo.create_item(db_session, title="t", category_id=category.id,
                            owner="A", severity=Severity.LOW, status=Status.OPEN)
    repo.update_item(db_session, item.id, status=Status.IN_PROGRESS)
    history = repo.get_item_history(db_session, item.id)
    assert len(history) == 1
    assert history[0].field == "status"
    assert history[0].old_value == "OPEN"
    assert history[0].new_value == "IN_PROGRESS"


def test_update_no_change_logs_nothing(db_session):
    category = repo.create_category(db_session, "Outdated systems")
    item = repo.create_item(db_session, title="t", category_id=category.id,
                            owner="A", severity=Severity.LOW, status=Status.OPEN)
    repo.update_item(db_session, item.id, status=Status.OPEN, owner="B")
    assert repo.get_item_history(db_session, item.id) == []


def test_update_logs_severity_and_status_together(db_session):
    category = repo.create_category(db_session, "Missing MFA")
    item = repo.create_item(db_session, title="t", category_id=category.id,
                            owner="A", severity=Severity.LOW, status=Status.OPEN)
    repo.update_item(db_session, item.id,
                     severity=Severity.CRITICAL, status=Status.IN_PROGRESS)
    fields = {h.field for h in repo.get_item_history(db_session, item.id)}
    assert fields == {"severity", "status"}
