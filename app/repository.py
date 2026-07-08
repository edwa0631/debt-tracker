from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Category, SecurityDebtItem, Severity, Status


def list_categories(db: Session):
    return db.query(Category).order_by(Category.name).all()


def create_category(db: Session, name: str) -> Category:
    category = Category(name=name)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def list_items(
    db: Session,
    *,
    search: str | None = None,
    category_id: int | None = None,
    severity: Severity | None = None,
    status: Status | None = None,
    owner: str | None = None,
    overdue_only: bool = False,
):
    query = db.query(SecurityDebtItem)
    if search:
        query = query.filter(SecurityDebtItem.title.ilike(f"%{search}%"))
    if category_id:
        query = query.filter(SecurityDebtItem.category_id == category_id)
    if severity:
        query = query.filter(SecurityDebtItem.severity == severity)
    if status:
        query = query.filter(SecurityDebtItem.status == status)
    if owner:
        query = query.filter(SecurityDebtItem.owner == owner)
    if overdue_only:
        query = query.filter(
            SecurityDebtItem.review_date.isnot(None),
            SecurityDebtItem.review_date < date.today(),
            SecurityDebtItem.status.notin_([Status.REMEDIATED, Status.CLOSED]),
        )
    return query.order_by(SecurityDebtItem.date_identified.asc()).all()


def list_owners(db: Session) -> list[str]:
    rows = (
        db.query(SecurityDebtItem.owner)
        .distinct()
        .order_by(SecurityDebtItem.owner)
        .all()
    )
    return [row[0] for row in rows]


def create_item(
    db: Session,
    *,
    title: str,
    category_id: int,
    owner: str,
    severity: Severity,
    status: Status,
    description: str | None = None,
    date_identified: date | None = None,
    review_date: date | None = None,
) -> SecurityDebtItem:
    item = SecurityDebtItem(
        title=title,
        description=description,
        category_id=category_id,
        owner=owner,
        severity=severity,
        status=status,
        date_identified=date_identified or date.today(),
        review_date=review_date,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def get_item(db: Session, item_id: int):
    return db.get(SecurityDebtItem, item_id)


def update_item(db: Session, item_id: int, **fields):
    item = get_item(db, item_id)
    if item is None:
        return None
    for key, value in fields.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, item_id: int) -> bool:
    item = get_item(db, item_id)
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


def count_by_severity(db: Session) -> dict:
    rows = (
        db.query(SecurityDebtItem.severity, func.count(SecurityDebtItem.id))
        .group_by(SecurityDebtItem.severity)
        .all()
    )
    return {severity: count for severity, count in rows}


def count_by_status(db: Session) -> dict:
    rows = (
        db.query(SecurityDebtItem.status, func.count(SecurityDebtItem.id))
        .group_by(SecurityDebtItem.status)
        .all()
    )
    return {status: count for status, count in rows}


def count_by_category(db: Session) -> list:
    rows = (
        db.query(Category.name, func.count(SecurityDebtItem.id))
        .outerjoin(SecurityDebtItem, SecurityDebtItem.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.name)
        .all()
    )
    return [(name, count) for name, count in rows]


def overdue_items(db: Session):
    return list_items(db, overdue_only=True)


def oldest_open_items(db: Session, limit: int = 5):
    return (
        db.query(SecurityDebtItem)
        .filter(SecurityDebtItem.status.notin_([Status.REMEDIATED, Status.CLOSED]))
        .order_by(SecurityDebtItem.date_identified.asc())
        .limit(limit)
        .all()
    )
