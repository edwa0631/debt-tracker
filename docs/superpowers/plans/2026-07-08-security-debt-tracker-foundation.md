# Security Debt Tracker — Foundation & CRUD Implementation Plan (Phase 1, M0–M2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a running FastAPI app where a user can create, list, edit, and delete security debt items backed by SQLite, with a seeded set of categories and demo data.

**Architecture:** Layered — SQLAlchemy models (`app/models.py`), a repository layer holding all query logic (`app/repository.py`), thin FastAPI routes rendering Jinja2 templates (`app/routes/`). Routes never touch the ORM directly; they call the repository. Database access in tests uses an in-memory SQLite engine with a dependency override.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, SQLAlchemy 2.x, Jinja2, python-multipart (form parsing), pytest, httpx (TestClient).

## Global Constraints

- Python 3.11 or newer.
- Dates stored as `date` (not `datetime`); ageing is pure date arithmetic. Only `created_at` / `updated_at` are `datetime`.
- Severity and Status are Python `enum.Enum` subclasses of `str`; DB, forms, and display all reference the same enums — no string literals elsewhere.
- Routes stay thin: all query and mutation logic lives in `app/repository.py`.
- `owner` is a plain text field (no user accounts in the MVP).
- Every task ends green (tests pass) and is committed.

## File Structure

- `requirements.txt` — pinned dependencies.
- `app/__init__.py` — marks the package.
- `app/database.py` — engine, `SessionLocal`, `Base`, `get_db` dependency.
- `app/models.py` — `Severity`, `Status` enums; `Category`, `SecurityDebtItem` models with computed `days_open` / `days_until_review` / `is_overdue` properties.
- `app/repository.py` — category + item query/mutation functions.
- `app/routes/__init__.py`
- `app/routes/items.py` — list / new / create / edit / update / delete routes.
- `app/routes/categories.py` — list + add category routes.
- `app/main.py` — app wiring, static mount, router include, `create_all`.
- `app/templates/base.html`, `items_list.html`, `item_form.html`, `categories.html`.
- `app/static/style.css`
- `seed.py` — seeds categories + demo items.
- `tests/conftest.py` — in-memory DB + TestClient fixtures.
- `tests/test_models.py`, `tests/test_repository.py`, `tests/test_items_routes.py`.

---

### Task 1: Project scaffolding, database module, health check

**Files:**
- Create: `requirements.txt`
- Create: `app/__init__.py` (empty)
- Create: `app/database.py`
- Create: `app/main.py`
- Create: `tests/__init__.py` (empty)
- Test: `tests/test_health.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `app.database.Base` (declarative base), `app.database.engine`, `app.database.SessionLocal`, `app.database.get_db` (generator dependency yielding a `Session`). `app.main.app` (FastAPI instance) exposing `GET /health` returning `{"status": "ok"}`.

- [ ] **Step 1: Create `requirements.txt`**

```
fastapi==0.115.0
uvicorn==0.30.6
sqlalchemy==2.0.35
jinja2==3.1.4
python-multipart==0.0.9
pytest==8.3.3
httpx==0.27.2
```

- [ ] **Step 2: Install dependencies**

Run: `pip install -r requirements.txt --break-system-packages`
Expected: installs without error.

- [ ] **Step 3: Create `app/__init__.py` and `tests/__init__.py`**

Both empty files.

- [ ] **Step 4: Create `app/database.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./security_debt.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 5: Write the failing test `tests/test_health.py`**

```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 6: Run test to verify it fails**

Run: `pytest tests/test_health.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.main'` (or ImportError).

- [ ] **Step 7: Create `app/main.py`**

```python
from fastapi import FastAPI

from app.database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Security Debt Tracker")


@app.get("/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 8: Run test to verify it passes**

Run: `pytest tests/test_health.py -v`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add requirements.txt app/__init__.py app/database.py app/main.py tests/__init__.py tests/test_health.py
git commit -m "chore: scaffold FastAPI app with database module and health check"
```

---

### Task 2: Enums and ORM models

**Files:**
- Create: `app/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: `app.database.Base`.
- Produces:
  - `Severity` (str Enum): `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
  - `Status` (str Enum): `OPEN`, `IN_PROGRESS`, `ACCEPTED_RISK`, `REMEDIATED`, `CLOSED`.
  - `Category(id, name)` with `items` relationship.
  - `SecurityDebtItem(id, title, description, category_id, severity, status, owner, date_identified, review_date, created_at, updated_at)` with `category` relationship and read-only properties `days_open` (int), `days_until_review` (int | None), `is_overdue` (bool).

- [ ] **Step 1: Write the failing test `tests/test_models.py`**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.models'`.

- [ ] **Step 3: Create `app/models.py`**

```python
import enum
from datetime import date, datetime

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
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_models.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add app/models.py tests/test_models.py
git commit -m "feat: add Category and SecurityDebtItem models with ageing properties"
```

---

### Task 3: Repository — categories and create/list items

**Files:**
- Create: `app/repository.py`
- Create: `tests/conftest.py`
- Test: `tests/test_repository.py`

**Interfaces:**
- Consumes: `app.models.Category`, `app.models.SecurityDebtItem`, `Severity`, `Status`; a `Session`.
- Produces (in `app/repository.py`):
  - `list_categories(db) -> list[Category]` (ordered by name)
  - `create_category(db, name: str) -> Category`
  - `list_items(db) -> list[SecurityDebtItem]` (ordered by `date_identified` ascending)
  - `create_item(db, *, title, category_id, owner, severity, status, description=None, date_identified=None, review_date=None) -> SecurityDebtItem`
- Produces (in `tests/conftest.py`): pytest fixture `db_session` yielding a fresh in-memory `Session` per test.

- [ ] **Step 1: Create `tests/conftest.py`**

```python
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
```

- [ ] **Step 2: Write the failing test `tests/test_repository.py`**

```python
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
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_repository.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.repository'`.

- [ ] **Step 4: Create `app/repository.py`**

```python
from datetime import date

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


def list_items(db: Session):
    return (
        db.query(SecurityDebtItem)
        .order_by(SecurityDebtItem.date_identified.asc())
        .all()
    )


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
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_repository.py -v`
Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add app/repository.py tests/conftest.py tests/test_repository.py
git commit -m "feat: add repository for category and item creation/listing"
```

---

### Task 4: Repository — get, update, delete item

**Files:**
- Modify: `app/repository.py`
- Modify: `tests/test_repository.py`

**Interfaces:**
- Consumes: existing repository module and `db_session` fixture.
- Produces (added to `app/repository.py`):
  - `get_item(db, item_id: int) -> SecurityDebtItem | None`
  - `update_item(db, item_id: int, **fields) -> SecurityDebtItem | None` (returns `None` if not found; otherwise sets each provided field and commits)
  - `delete_item(db, item_id: int) -> bool` (`True` if deleted, `False` if not found)

- [ ] **Step 1: Add failing tests to `tests/test_repository.py`**

Append:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_repository.py -v`
Expected: FAIL — `AttributeError: module 'app.repository' has no attribute 'get_item'`.

- [ ] **Step 3: Add implementation to `app/repository.py`**

Append:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_repository.py -v`
Expected: PASS (7 tests total).

- [ ] **Step 5: Commit**

```bash
git add app/repository.py tests/test_repository.py
git commit -m "feat: add get/update/delete item repository functions"
```

---

### Task 5: Seed script

**Files:**
- Create: `seed.py`

**Interfaces:**
- Consumes: `app.database.Base`, `engine`, `SessionLocal`; `app.repository`; `Severity`, `Status`.
- Produces: running `python seed.py` creates tables (if missing) and inserts the six standard categories plus several demo items. Idempotent guard: does nothing if categories already exist.

- [ ] **Step 1: Create `seed.py`**

```python
from datetime import date, timedelta

from app.database import Base, SessionLocal, engine
from app import repository as repo
from app.models import Category, Severity, Status

CATEGORIES = [
    "Outdated systems",
    "Missing MFA",
    "Legacy applications",
    "Expired certificates",
    "Temporary firewall rules",
    "Security exceptions",
]


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Category).count() > 0:
            print("Database already seeded; skipping.")
            return

        cats = {name: repo.create_category(db, name) for name in CATEGORIES}

        repo.create_item(
            db,
            title="Windows Server 2012 still in production",
            description="EOL OS hosting the internal wiki.",
            category_id=cats["Outdated systems"].id,
            owner="Infrastructure",
            severity=Severity.HIGH,
            status=Status.OPEN,
            date_identified=date.today() - timedelta(days=60),
            review_date=date.today() - timedelta(days=5),
        )
        repo.create_item(
            db,
            title="No MFA on VPN gateway",
            description="Remote access relies on password only.",
            category_id=cats["Missing MFA"].id,
            owner="IT Security",
            severity=Severity.CRITICAL,
            status=Status.IN_PROGRESS,
            date_identified=date.today() - timedelta(days=20),
            review_date=date.today() + timedelta(days=10),
        )
        repo.create_item(
            db,
            title="Wildcard TLS cert expiring soon",
            description="*.example.com renewal not automated.",
            category_id=cats["Expired certificates"].id,
            owner="Platform",
            severity=Severity.MEDIUM,
            status=Status.OPEN,
            date_identified=date.today() - timedelta(days=8),
            review_date=date.today() + timedelta(days=3),
        )
        repo.create_item(
            db,
            title="Temporary firewall rule for vendor demo",
            description="Rule opened for a POC, never removed.",
            category_id=cats["Temporary firewall rules"].id,
            owner="Network",
            severity=Severity.MEDIUM,
            status=Status.ACCEPTED_RISK,
            date_identified=date.today() - timedelta(days=120),
            review_date=date.today() - timedelta(days=30),
        )
        print("Seeded categories and demo items.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
```

- [ ] **Step 2: Run the seed script**

Run: `python seed.py`
Expected: prints `Seeded categories and demo items.`

- [ ] **Step 3: Run again to verify idempotency**

Run: `python seed.py`
Expected: prints `Database already seeded; skipping.`

- [ ] **Step 4: Commit**

```bash
git add seed.py
git commit -m "feat: add seed script with standard categories and demo items"
```

---

### Task 6: Templates, static CSS, and item list route

**Files:**
- Create: `app/templates/base.html`
- Create: `app/templates/items_list.html`
- Create: `app/static/style.css`
- Create: `app/routes/__init__.py` (empty)
- Create: `app/routes/items.py`
- Modify: `app/main.py`
- Test: `tests/test_items_routes.py`

**Interfaces:**
- Consumes: `app.repository.list_items`, `app.database.get_db`.
- Produces: `app.routes.items.router` (an `APIRouter`) with `GET /` returning an HTML list of items. `app.main.app` mounts `/static` and includes the router. A shared `templates` Jinja2Templates instance is created in `app/routes/items.py` from directory `app/templates`.

- [ ] **Step 1: Create `app/templates/base.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Security Debt Tracker{% endblock %}</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <header>
        <h1><a href="/">Security Debt Tracker</a></h1>
        <nav>
            <a href="/items/new">+ New item</a>
            <a href="/categories">Categories</a>
        </nav>
    </header>
    <main>
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

- [ ] **Step 2: Create `app/templates/items_list.html`**

```html
{% extends "base.html" %}
{% block content %}
<h2>Security debt items</h2>
<table>
    <thead>
        <tr>
            <th>Title</th><th>Category</th><th>Severity</th>
            <th>Status</th><th>Owner</th><th>Days open</th><th></th>
        </tr>
    </thead>
    <tbody>
    {% for item in items %}
        <tr class="{{ 'overdue' if item.is_overdue else '' }}">
            <td>{{ item.title }}</td>
            <td>{{ item.category.name }}</td>
            <td>{{ item.severity.value }}</td>
            <td>{{ item.status.value }}</td>
            <td>{{ item.owner }}</td>
            <td>{{ item.days_open }}</td>
            <td><a href="/items/{{ item.id }}/edit">Edit</a></td>
        </tr>
    {% else %}
        <tr><td colspan="7">No items yet.</td></tr>
    {% endfor %}
    </tbody>
</table>
{% endblock %}
```

- [ ] **Step 3: Create `app/static/style.css`**

```css
body { font-family: system-ui, sans-serif; margin: 0; color: #1a1a2e; }
header { background: #16213e; color: #fff; padding: 1rem 2rem;
         display: flex; justify-content: space-between; align-items: center; }
header h1 a, header nav a { color: #fff; text-decoration: none; }
header nav a { margin-left: 1.5rem; }
main { padding: 2rem; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: 0.6rem; border-bottom: 1px solid #ddd; }
tr.overdue { background: #fdecea; }
form label { display: block; margin: 0.8rem 0 0.2rem; font-weight: 600; }
form input, form select, form textarea { width: 100%; max-width: 480px; padding: 0.4rem; }
button, .btn { background: #0f3460; color: #fff; border: 0; padding: 0.6rem 1.2rem;
               border-radius: 4px; cursor: pointer; text-decoration: none; }
```

- [ ] **Step 4: Create `app/routes/__init__.py`** (empty file)

- [ ] **Step 5: Write the failing test `tests/test_items_routes.py`**

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app import repository as repo
from app.models import Severity, Status


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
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
```

- [ ] **Step 6: Run test to verify it fails**

Run: `pytest tests/test_items_routes.py -v`
Expected: FAIL — the `/` route does not exist yet (404), so the assertion on body text fails.

- [ ] **Step 7: Create `app/routes/items.py`**

```python
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app import repository as repo

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def list_items(request: Request, db: Session = Depends(get_db)):
    items = repo.list_items(db)
    return templates.TemplateResponse(
        "items_list.html", {"request": request, "items": items}
    )
```

- [ ] **Step 8: Update `app/main.py` to mount static and include the router**

Replace the file contents with:

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routes import items

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Security Debt Tracker")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(items.router)


@app.get("/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `pytest tests/test_items_routes.py tests/test_health.py -v`
Expected: PASS.

- [ ] **Step 10: Commit**

```bash
git add app/templates app/static app/routes/__init__.py app/routes/items.py app/main.py tests/test_items_routes.py
git commit -m "feat: add item list page with base layout and styling"
```

---

### Task 7: Create-item form and route

**Files:**
- Create: `app/templates/item_form.html`
- Modify: `app/routes/items.py`
- Modify: `tests/test_items_routes.py`

**Interfaces:**
- Consumes: `repo.list_categories`, `repo.create_item`, `Severity`, `Status`.
- Produces: `GET /items/new` renders an empty form; `POST /items` creates an item from form fields (`title`, `description`, `category_id`, `severity`, `status`, `owner`, `date_identified`, `review_date`) and redirects to `/` with status 303. Empty `description` / `review_date` become `None`.

- [ ] **Step 1: Create `app/templates/item_form.html`**

```html
{% extends "base.html" %}
{% block content %}
<h2>{{ "Edit" if item else "New" }} security debt item</h2>
<form method="post" action="{{ form_action }}">
    <label>Title</label>
    <input name="title" required value="{{ item.title if item else '' }}">

    <label>Description</label>
    <textarea name="description" rows="3">{{ item.description if item and item.description else '' }}</textarea>

    <label>Category</label>
    <select name="category_id" required>
        {% for c in categories %}
        <option value="{{ c.id }}" {{ 'selected' if item and item.category_id == c.id else '' }}>{{ c.name }}</option>
        {% endfor %}
    </select>

    <label>Severity</label>
    <select name="severity">
        {% for s in severities %}
        <option value="{{ s.value }}" {{ 'selected' if item and item.severity == s else '' }}>{{ s.value }}</option>
        {% endfor %}
    </select>

    <label>Status</label>
    <select name="status">
        {% for s in statuses %}
        <option value="{{ s.value }}" {{ 'selected' if item and item.status == s else '' }}>{{ s.value }}</option>
        {% endfor %}
    </select>

    <label>Owner</label>
    <input name="owner" required value="{{ item.owner if item else '' }}">

    <label>Date identified</label>
    <input type="date" name="date_identified" value="{{ item.date_identified.isoformat() if item else '' }}">

    <label>Review date</label>
    <input type="date" name="review_date" value="{{ item.review_date.isoformat() if item and item.review_date else '' }}">

    <p><button type="submit">Save</button></p>
</form>
{% endblock %}
```

- [ ] **Step 2: Add failing tests to `tests/test_items_routes.py`**

Append:

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/test_items_routes.py -v`
Expected: FAIL — `/items/new` and `POST /items` return 404.

- [ ] **Step 4: Add routes to `app/routes/items.py`**

Add these imports at the top (merge with existing import lines):

```python
from datetime import date

from fastapi import Form
from fastapi.responses import RedirectResponse

from app.models import Severity, Status
```

Add a helper and the routes at the end of the file:

```python
def _parse_date(value: str | None):
    return date.fromisoformat(value) if value else None


@router.get("/items/new", response_class=HTMLResponse)
def new_item_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "item_form.html",
        {
            "request": request,
            "item": None,
            "form_action": "/items",
            "categories": repo.list_categories(db),
            "severities": list(Severity),
            "statuses": list(Status),
        },
    )


@router.post("/items")
def create_item(
    title: str = Form(...),
    description: str = Form(""),
    category_id: int = Form(...),
    severity: Severity = Form(...),
    status: Status = Form(...),
    owner: str = Form(...),
    date_identified: str = Form(""),
    review_date: str = Form(""),
    db: Session = Depends(get_db),
):
    repo.create_item(
        db,
        title=title,
        description=description or None,
        category_id=category_id,
        severity=severity,
        status=status,
        owner=owner,
        date_identified=_parse_date(date_identified),
        review_date=_parse_date(review_date),
    )
    return RedirectResponse(url="/", status_code=303)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_items_routes.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add app/templates/item_form.html app/routes/items.py tests/test_items_routes.py
git commit -m "feat: add create-item form and POST route"
```

---

### Task 8: Edit and update item

**Files:**
- Modify: `app/routes/items.py`
- Modify: `tests/test_items_routes.py`

**Interfaces:**
- Consumes: `repo.get_item`, `repo.update_item`, `repo.list_categories`.
- Produces: `GET /items/{item_id}/edit` renders the form pre-filled (404 if not found); `POST /items/{item_id}` updates all editable fields and redirects to `/` (303).

- [ ] **Step 1: Add failing tests to `tests/test_items_routes.py`**

Append:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_items_routes.py -v`
Expected: FAIL — edit/update routes return 404 or 405.

- [ ] **Step 3: Add routes to `app/routes/items.py`**

Add `HTTPException` to the FastAPI import line, then append:

```python
@router.get("/items/{item_id}/edit", response_class=HTMLResponse)
def edit_item_form(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = repo.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return templates.TemplateResponse(
        "item_form.html",
        {
            "request": request,
            "item": item,
            "form_action": f"/items/{item_id}",
            "categories": repo.list_categories(db),
            "severities": list(Severity),
            "statuses": list(Status),
        },
    )


@router.post("/items/{item_id}")
def update_item(
    item_id: int,
    title: str = Form(...),
    description: str = Form(""),
    category_id: int = Form(...),
    severity: Severity = Form(...),
    status: Status = Form(...),
    owner: str = Form(...),
    date_identified: str = Form(""),
    review_date: str = Form(""),
    db: Session = Depends(get_db),
):
    updated = repo.update_item(
        db,
        item_id,
        title=title,
        description=description or None,
        category_id=category_id,
        severity=severity,
        status=status,
        owner=owner,
        date_identified=_parse_date(date_identified),
        review_date=_parse_date(review_date),
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return RedirectResponse(url="/", status_code=303)
```

Make sure the top import line reads:
`from fastapi import APIRouter, Depends, Form, HTTPException, Request`

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_items_routes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/routes/items.py tests/test_items_routes.py
git commit -m "feat: add edit form and update route for items"
```

---

### Task 9: Delete item

**Files:**
- Modify: `app/routes/items.py`
- Modify: `app/templates/items_list.html`
- Modify: `tests/test_items_routes.py`

**Interfaces:**
- Consumes: `repo.delete_item`.
- Produces: `POST /items/{item_id}/delete` deletes the item and redirects to `/` (303); a delete button appears in each list row.

- [ ] **Step 1: Add failing test to `tests/test_items_routes.py`**

Append:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_items_routes.py -v`
Expected: FAIL — delete route returns 404/405.

- [ ] **Step 3: Add route to `app/routes/items.py`**

Append:

```python
@router.post("/items/{item_id}/delete")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    repo.delete_item(db, item_id)
    return RedirectResponse(url="/", status_code=303)
```

- [ ] **Step 4: Add a delete button to `app/templates/items_list.html`**

Replace the edit cell line
`<td><a href="/items/{{ item.id }}/edit">Edit</a></td>`
with:

```html
<td>
    <a href="/items/{{ item.id }}/edit">Edit</a>
    <form method="post" action="/items/{{ item.id }}/delete" style="display:inline"
          onsubmit="return confirm('Delete this item?');">
        <button type="submit">Delete</button>
    </form>
</td>
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest -v`
Expected: PASS (entire suite green).

- [ ] **Step 6: Commit**

```bash
git add app/routes/items.py app/templates/items_list.html tests/test_items_routes.py
git commit -m "feat: add delete item route and list-row delete button"
```

---

### Task 10: Category management (list + add)

**Files:**
- Create: `app/templates/categories.html`
- Create: `app/routes/categories.py`
- Modify: `app/main.py`
- Modify: `tests/test_items_routes.py` (reuse the `client` fixture)

**Interfaces:**
- Consumes: `repo.list_categories`, `repo.create_category`.
- Produces: `app.routes.categories.router` with `GET /categories` (list + add form) and `POST /categories` (create, redirect to `/categories`, 303). Router included in `app.main`.

- [ ] **Step 1: Create `app/templates/categories.html`**

```html
{% extends "base.html" %}
{% block content %}
<h2>Categories</h2>
<ul>
    {% for c in categories %}<li>{{ c.name }}</li>{% endfor %}
</ul>
<form method="post" action="/categories">
    <label>New category name</label>
    <input name="name" required>
    <p><button type="submit">Add category</button></p>
</form>
{% endblock %}
```

- [ ] **Step 2: Add failing test to `tests/test_items_routes.py`**

Append:

```python
def test_add_and_list_category(client):
    response = client.post(
        "/categories", data={"name": "Unpatched appliances"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "Unpatched appliances" in client.get("/categories").text
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_items_routes.py::test_add_and_list_category -v`
Expected: FAIL — `/categories` returns 404.

- [ ] **Step 4: Create `app/routes/categories.py`**

```python
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app import repository as repo

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/categories", response_class=HTMLResponse)
def list_categories(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "categories.html",
        {"request": request, "categories": repo.list_categories(db)},
    )


@router.post("/categories")
def add_category(name: str = Form(...), db: Session = Depends(get_db)):
    repo.create_category(db, name)
    return RedirectResponse(url="/categories", status_code=303)
```

- [ ] **Step 5: Include the router in `app/main.py`**

Change `from app.routes import items` to `from app.routes import items, categories`, and add below the items include line:
`app.include_router(categories.router)`

- [ ] **Step 6: Run the full suite to verify it passes**

Run: `pytest -v`
Expected: PASS (whole suite green).

- [ ] **Step 7: Manual smoke check**

Run: `python seed.py && uvicorn app.main:app --reload`
Open `http://127.0.0.1:8000/` — the seeded items appear, overdue ones are highlighted, and New/Edit/Delete/Categories all work.

- [ ] **Step 8: Commit**

```bash
git add app/templates/categories.html app/routes/categories.py app/main.py tests/test_items_routes.py
git commit -m "feat: add category list and create management page"
```

---

## Self-Review

**Spec coverage (Phase 1 = M0–M2):**
- M0 setup / running app / health check → Task 1. ✓
- M1 data model (Category, SecurityDebtItem, enums, computed properties) → Task 2; seed → Task 5. ✓
- M2 CRUD (create/list/edit/delete) → Tasks 3, 4, 6, 7, 8, 9. ✓
- Categories as a managed lookup → Task 10. ✓
- Out of Phase 1 scope (later plans): search/filter (M3), dashboard (M4), ageing UI beyond `days_open`/overdue flag (M5), change history (M6), CSV export (M7), full test/README pass (M8). The `days_open`/`is_overdue` properties are built here because the model owns them; their richer UI treatment is M4/M5.

**Placeholder scan:** No TBD/TODO; every code and test step contains complete content. ✓

**Type consistency:** `create_item` keyword-only signature is identical across repository definition (Task 3), route callers (Tasks 7, 8), and seed (Task 5). `update_item(db, item_id, **fields)` matches its callers. `_parse_date` defined once in Task 7 and reused in Task 8 (same file). Enum values (`"HIGH"`, `"OPEN"`, etc.) in form posts match the `str` enum member values. Template variable names (`item`, `categories`, `severities`, `statuses`, `form_action`) are consistent between `item_form.html` and both routes that render it. ✓
