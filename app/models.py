import enum
from datetime import date, datetime, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Severity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Status(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    ACCEPTED_RISK = "ACCEPTED_RISK"
    REMEDIATED = "REMEDIATED"
    CLOSED = "CLOSED"


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)

    items = relationship("SecurityDebtItem", back_populates="category")


class SecurityDebtItem(Base):
    __tablename__ = "security_debt_items"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    severity = Column(SAEnum(Severity), nullable=False, default=Severity.MEDIUM)
    status = Column(SAEnum(Status), nullable=False, default=Status.OPEN)
    owner = Column(String, nullable=False)
    date_identified = Column(Date, nullable=False, default=date.today)
    review_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    category = relationship("Category", back_populates="items")

    @property
    def days_open(self) -> int:
        return (date.today() - self.date_identified).days

    @property
    def days_until_review(self):
        if self.review_date is None:
            return None
        return (self.review_date - date.today()).days

    @property
    def is_overdue(self) -> bool:
        if self.review_date is None:
            return False
        return self.review_date < date.today() and self.status not in (
            Status.REMEDIATED,
            Status.CLOSED,
        )


class ItemHistory(Base):
    __tablename__ = "item_history"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("security_debt_items.id"), nullable=False)
    changed_at = Column(DateTime, default=_utcnow)
    field = Column(String, nullable=False)
    old_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
