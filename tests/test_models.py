from datetime import date, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Category, SecurityDebtItem, Severity, Status


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_create_and_query_item():
    db = make_session()
    category = Category(name="Expired certificates")
    db.add(category)
    db.commit()

    item = SecurityDebtItem(
        title="TLS cert on api.example.com expiring",
        category_id=category.id,
        owner="Platform Team",
        severity=Severity.HIGH,
        status=Status.OPEN,
        date_identified=date.today() - timedelta(days=10),
        review_date=date.today() - timedelta(days=2),
    )
    db.add(item)
    db.commit()

    fetched = db.query(SecurityDebtItem).one()
    assert fetched.title == "TLS cert on api.example.com expiring"
    assert fetched.category.name == "Expired certificates"
    assert fetched.severity is Severity.HIGH


def test_days_open_and_review_properties():
    db = make_session()
    category = Category(name="Missing MFA")
    db.add(category)
    db.commit()
    item = SecurityDebtItem(
        title="No MFA on VPN",
        category_id=category.id,
        owner="IT",
        severity=Severity.CRITICAL,
        status=Status.OPEN,
        date_identified=date.today() - timedelta(days=30),
        review_date=date.today() - timedelta(days=5),
    )
    db.add(item)
    db.commit()

    assert item.days_open == 30
    assert item.days_until_review == -5
    assert item.is_overdue is True


def test_not_overdue_when_remediated():
    db = make_session()
    category = Category(name="Legacy applications")
    db.add(category)
    db.commit()
    item = SecurityDebtItem(
        title="Old CRM",
        category_id=category.id,
        owner="Sales Ops",
        severity=Severity.MEDIUM,
        status=Status.REMEDIATED,
        date_identified=date.today() - timedelta(days=100),
        review_date=date.today() - timedelta(days=1),
    )
    db.add(item)
    db.commit()
    assert item.is_overdue is False


def test_review_properties_none_when_no_review_date():
    db = make_session()
    category = Category(name="Temporary firewall rules")
    db.add(category)
    db.commit()
    item = SecurityDebtItem(
        title="Temp rule opened for vendor",
        category_id=category.id,
        owner="Network",
        severity=Severity.LOW,
        status=Status.OPEN,
        date_identified=date.today(),
        review_date=None,
    )
    db.add(item)
    db.commit()
    assert item.days_until_review is None
    assert item.is_overdue is False


def test_item_history_row():
    from app.models import ItemHistory
    db = make_session()
    category = Category(name="Missing MFA")
    db.add(category)
    db.commit()
    item = SecurityDebtItem(
        title="MFA gap", category_id=category.id, owner="Sec",
        severity=Severity.LOW, status=Status.OPEN,
        date_identified=date.today(),
    )
    db.add(item)
    db.commit()

    entry = ItemHistory(
        item_id=item.id, field="status", old_value="OPEN", new_value="IN_PROGRESS"
    )
    db.add(entry)
    db.commit()

    fetched = db.query(ItemHistory).one()
    assert fetched.item_id == item.id
    assert fetched.field == "status"
    assert fetched.old_value == "OPEN"
    assert fetched.new_value == "IN_PROGRESS"
    assert fetched.changed_at is not None
