# Security Debt Tracker — Search, Dashboard & Ageing UI Plan (Phase 2, M3–M5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add search & filtering to the item list, a dashboard summarising the security-debt picture, and richer ageing/review-date display.

**Architecture:** Extend the existing repository with filtered queries and aggregation helpers (all logic stays in `app/repository.py`); add a dashboard route/template; enhance the list route and template with a filter form and a review-status column. Routes stay thin.

**Tech Stack:** Same as Phase 1 — FastAPI, Jinja2, SQLAlchemy, SQLite, pytest.

## Global Constraints

- All query/aggregation logic lives in `app/repository.py`; routes only marshal params.
- Filtering is composable: several optional filters build one query incrementally.
- Aggregations use SQL `GROUP BY` / `func.count`, never Python loops over all rows.
- Overdue is expressed in SQL as `review_date < today AND status NOT IN (REMEDIATED, CLOSED)` (matching the model's `is_overdue` property).
- `/` remains the item list; the dashboard is a new page at `/dashboard`. Existing Phase 1 tests must keep passing.
- Every task ends green and is committed.

## File Structure

- Modify `app/repository.py` — extend `list_items`; add `list_owners`, `count_by_severity`, `count_by_status`, `count_by_category`, `overdue_items`, `oldest_open_items`.
- Modify `app/routes/items.py` — list route reads filter query params.
- Create `app/routes/dashboard.py` — dashboard route.
- Modify `app/main.py` — include dashboard router.
- Modify `app/templates/items_list.html` — filter form + review column.
- Modify `app/templates/base.html` — Dashboard nav link.
- Create `app/templates/dashboard.html`.
- Modify `app/static/style.css` — dashboard cards + filter bar.
- Modify `tests/test_repository.py`, `tests/test_items_routes.py`; create `tests/test_dashboard.py`.

---

### Task 1: Repository filtering + owner list

**Files:** Modify `app/repository.py`; modify `tests/test_repository.py`.

**Interfaces:**
- Produces:
  - `list_items(db, *, search=None, category_id=None, severity=None, status=None, owner=None, overdue_only=False)` — optional filters combined with AND; ordered by `date_identified` asc. `search` is case-insensitive substring on title. `overdue_only` applies the SQL overdue condition. Called with no kwargs it behaves exactly as before.
  - `list_owners(db) -> list[str]` — distinct owners, sorted.

- [ ] **Step 1: Add failing tests to `tests/test_repository.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_repository.py -k "search or filter_by_severity or overdue_only or list_owners" -v`
Expected: FAIL (`list_items()` got unexpected keyword / no `list_owners`).

- [ ] **Step 3: Replace `list_items` and add `list_owners` in `app/repository.py`**

Replace the existing `list_items` function with:

```python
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
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_repository.py -v`
Expected: PASS (all repository tests, old and new).

- [ ] **Step 5: Commit**

```bash
git add app/repository.py tests/test_repository.py
git commit -m "feat: add composable item filters and owner listing"
```

---

### Task 2: List route + filter form UI

**Files:** Modify `app/routes/items.py`; modify `app/templates/items_list.html`; modify `app/static/style.css`; modify `tests/test_items_routes.py`.

**Interfaces:**
- `GET /` accepts optional query params `search`, `category_id`, `severity`, `status`, `owner`, `overdue_only` (checkbox → `"on"`). Blank params mean no filter. Route converts `severity`/`status` strings to enums and passes filters to `repo.list_items`, plus the option lists and current values to the template.

- [ ] **Step 1: Add failing tests to `tests/test_items_routes.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_items_routes.py -k "filters_by" -v`
Expected: FAIL — filtering not wired, both items still shown.

- [ ] **Step 3: Replace the `list_items` route in `app/routes/items.py`**

```python
@router.get("/", response_class=HTMLResponse)
def list_items(
    request: Request,
    search: str = "",
    category_id: str = "",
    severity: str = "",
    status: str = "",
    owner: str = "",
    overdue_only: str = "",
    db: Session = Depends(get_db),
):
    items = repo.list_items(
        db,
        search=search or None,
        category_id=int(category_id) if category_id else None,
        severity=Severity(severity) if severity else None,
        status=Status(status) if status else None,
        owner=owner or None,
        overdue_only=bool(overdue_only),
    )
    return templates.TemplateResponse(
        request,
        "items_list.html",
        {
            "items": items,
            "categories": repo.list_categories(db),
            "owners": repo.list_owners(db),
            "severities": list(Severity),
            "statuses": list(Status),
            "filters": {
                "search": search,
                "category_id": category_id,
                "severity": severity,
                "status": status,
                "owner": owner,
                "overdue_only": overdue_only,
            },
        },
    )
```

- [ ] **Step 4: Add the filter form to `app/templates/items_list.html`**

Insert immediately after the `<h2>Security debt items</h2>` line:

```html
<form method="get" class="filter-bar">
    <input type="text" name="search" placeholder="Search title..." value="{{ filters.search }}">
    <select name="category_id">
        <option value="">All categories</option>
        {% for c in categories %}
        <option value="{{ c.id }}" {{ 'selected' if filters.category_id == c.id|string else '' }}>{{ c.name }}</option>
        {% endfor %}
    </select>
    <select name="severity">
        <option value="">All severities</option>
        {% for s in severities %}
        <option value="{{ s.value }}" {{ 'selected' if filters.severity == s.value else '' }}>{{ s.value }}</option>
        {% endfor %}
    </select>
    <select name="status">
        <option value="">All statuses</option>
        {% for s in statuses %}
        <option value="{{ s.value }}" {{ 'selected' if filters.status == s.value else '' }}>{{ s.value }}</option>
        {% endfor %}
    </select>
    <select name="owner">
        <option value="">All owners</option>
        {% for o in owners %}
        <option value="{{ o }}" {{ 'selected' if filters.owner == o else '' }}>{{ o }}</option>
        {% endfor %}
    </select>
    <label class="inline"><input type="checkbox" name="overdue_only" {{ 'checked' if filters.overdue_only else '' }}> Overdue only</label>
    <button type="submit">Filter</button>
    <a class="btn" href="/">Clear</a>
</form>
```

- [ ] **Step 5: Add filter-bar styling to `app/static/style.css`**

Append:

```css
.filter-bar { display: flex; flex-wrap: wrap; gap: 0.6rem; align-items: center;
              margin-bottom: 1rem; }
.filter-bar input[type="text"], .filter-bar select { max-width: 200px; padding: 0.4rem; }
.filter-bar label.inline { display: inline; margin: 0; font-weight: 400; }
```

- [ ] **Step 6: Run to verify pass**

Run: `pytest tests/test_items_routes.py -v`
Expected: PASS (all route tests).

- [ ] **Step 7: Commit**

```bash
git add app/routes/items.py app/templates/items_list.html app/static/style.css tests/test_items_routes.py
git commit -m "feat: add search and filter controls to item list"
```

---

### Task 3: Dashboard aggregation helpers

**Files:** Modify `app/repository.py`; modify `tests/test_repository.py`.

**Interfaces:**
- `count_by_severity(db) -> dict[Severity, int]`
- `count_by_status(db) -> dict[Status, int]`
- `count_by_category(db) -> list[tuple[str, int]]` (category name, count; includes zero-count categories; sorted by name)
- `overdue_items(db) -> list[SecurityDebtItem]` (same set as `list_items(overdue_only=True)`)
- `oldest_open_items(db, limit=5) -> list[SecurityDebtItem]` (status not REMEDIATED/CLOSED, oldest `date_identified` first)

- [ ] **Step 1: Add failing tests to `tests/test_repository.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_repository.py -k "count_by or oldest_open" -v`
Expected: FAIL — functions not defined.

- [ ] **Step 3: Add helpers to `app/repository.py`**

Add `from sqlalchemy import func` to the imports, add `Category` is already imported, then append:

```python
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
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_repository.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/repository.py tests/test_repository.py
git commit -m "feat: add dashboard aggregation helpers"
```

---

### Task 4: Dashboard route + template

**Files:** Create `app/routes/dashboard.py`; modify `app/main.py`; create `app/templates/dashboard.html`; modify `app/templates/base.html`; modify `app/static/style.css`; create `tests/test_dashboard.py`.

**Interfaces:**
- `app.routes.dashboard.router` with `GET /dashboard` rendering totals, severity/status/category counts, overdue list, and oldest-open list.
- `base.html` gains a Dashboard nav link.

- [ ] **Step 1: Create failing test `tests/test_dashboard.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_dashboard.py -v`
Expected: FAIL — `/dashboard` returns 404.

- [ ] **Step 3: Create `app/routes/dashboard.py`**

```python
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app import repository as repo
from app.models import Severity, Status

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    severity_counts = repo.count_by_severity(db)
    status_counts = repo.count_by_status(db)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "total": len(repo.list_items(db)),
            "severities": list(Severity),
            "statuses": list(Status),
            "severity_counts": severity_counts,
            "status_counts": status_counts,
            "category_counts": repo.count_by_category(db),
            "overdue": repo.overdue_items(db),
            "oldest_open": repo.oldest_open_items(db),
        },
    )
```

- [ ] **Step 4: Include the router in `app/main.py`**

Change `from app.routes import items, categories` to `from app.routes import items, categories, dashboard`, and add after the categories include:
`app.include_router(dashboard.router)`

- [ ] **Step 5: Create `app/templates/dashboard.html`**

```html
{% extends "base.html" %}
{% block content %}
<h2>Security debt overview</h2>
<div class="cards">
    <div class="card"><span class="num">{{ total }}</span><span>Total items</span></div>
    <div class="card"><span class="num">{{ overdue|length }}</span><span>Overdue for review</span></div>
</div>

<div class="panels">
    <section>
        <h3>By severity</h3>
        <ul>{% for s in severities %}<li>{{ s.value }}: {{ severity_counts.get(s, 0) }}</li>{% endfor %}</ul>
    </section>
    <section>
        <h3>By status</h3>
        <ul>{% for s in statuses %}<li>{{ s.value }}: {{ status_counts.get(s, 0) }}</li>{% endfor %}</ul>
    </section>
    <section>
        <h3>By category</h3>
        <ul>{% for name, count in category_counts %}<li>{{ name }}: {{ count }}</li>{% endfor %}</ul>
    </section>
</div>

<h3>Overdue for review</h3>
<table>
    <thead><tr><th>Title</th><th>Severity</th><th>Owner</th><th>Days overdue</th></tr></thead>
    <tbody>
    {% for item in overdue %}
        <tr class="overdue"><td><a href="/items/{{ item.id }}/edit">{{ item.title }}</a></td>
            <td>{{ item.severity.value }}</td><td>{{ item.owner }}</td>
            <td>{{ -item.days_until_review }}</td></tr>
    {% else %}<tr><td colspan="4">Nothing overdue.</td></tr>{% endfor %}
    </tbody>
</table>

<h3>Oldest open items</h3>
<table>
    <thead><tr><th>Title</th><th>Status</th><th>Owner</th><th>Days open</th></tr></thead>
    <tbody>
    {% for item in oldest_open %}
        <tr><td><a href="/items/{{ item.id }}/edit">{{ item.title }}</a></td>
            <td>{{ item.status.value }}</td><td>{{ item.owner }}</td>
            <td>{{ item.days_open }}</td></tr>
    {% else %}<tr><td colspan="4">No open items.</td></tr>{% endfor %}
    </tbody>
</table>
{% endblock %}
```

- [ ] **Step 6: Add the Dashboard nav link in `app/templates/base.html`**

Change the nav block so the first link is the dashboard:

```html
        <nav>
            <a href="/dashboard">Dashboard</a>
            <a href="/">All items</a>
            <a href="/items/new">+ New item</a>
            <a href="/categories">Categories</a>
        </nav>
```

- [ ] **Step 7: Add dashboard styling to `app/static/style.css`**

Append:

```css
.cards { display: flex; gap: 1rem; margin-bottom: 1.5rem; }
.card { background: #0f3460; color: #fff; border-radius: 8px; padding: 1rem 1.5rem;
        display: flex; flex-direction: column; min-width: 140px; }
.card .num { font-size: 2rem; font-weight: 700; }
.panels { display: flex; flex-wrap: wrap; gap: 2rem; margin-bottom: 1.5rem; }
.panels section { min-width: 180px; }
.panels ul { list-style: none; padding: 0; }
.panels li { padding: 0.2rem 0; border-bottom: 1px solid #eee; }
```

- [ ] **Step 8: Run to verify pass**

Run: `pytest -v`
Expected: PASS (whole suite, Phase 1 + Phase 2).

- [ ] **Step 9: Commit**

```bash
git add app/routes/dashboard.py app/main.py app/templates/dashboard.html app/templates/base.html app/static/style.css tests/test_dashboard.py
git commit -m "feat: add dashboard page with counts, overdue and oldest-open panels"
```

---

### Task 5: Review-status column on the item list

**Files:** Modify `app/templates/items_list.html`; modify `tests/test_items_routes.py`.

**Interfaces:** The list table gains a "Review" column showing days until review, "Overdue" when overdue, or "—" when no review date.

- [ ] **Step 1: Add failing test to `tests/test_items_routes.py`**

```python
def test_list_shows_overdue_label(client):
    from datetime import date, timedelta
    db = client._session_factory()
    category = repo.create_category(db, "Expired certificates")
    repo.create_item(db, title="Lapsed cert", category_id=category.id,
                     owner="Platform", severity=Severity.HIGH, status=Status.OPEN,
                     review_date=date.today() - timedelta(days=2))
    db.close()
    text = client.get("/").text
    assert "Overdue" in text
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_items_routes.py::test_list_shows_overdue_label -v`
Expected: FAIL — no "Overdue" label rendered.

- [ ] **Step 3: Add the Review column to `app/templates/items_list.html`**

In the `<thead>` row, add a header before the empty actions header:
`<th>Review</th>`

In the `<tbody>` row, add this cell before the actions `<td>`:

```html
            <td>
                {% if item.review_date is none %}—
                {% elif item.is_overdue %}<span class="badge-overdue">Overdue</span>
                {% else %}in {{ item.days_until_review }}d{% endif %}
            </td>
```

Update the empty-state colspan from `7` to `8`.

- [ ] **Step 4: Add badge styling to `app/static/style.css`**

Append:

```css
.badge-overdue { background: #c0392b; color: #fff; padding: 0.1rem 0.5rem;
                 border-radius: 10px; font-size: 0.8rem; }
```

- [ ] **Step 5: Run to verify pass**

Run: `pytest -v`
Expected: PASS (whole suite).

- [ ] **Step 6: Commit**

```bash
git add app/templates/items_list.html app/static/style.css tests/test_items_routes.py
git commit -m "feat: show review status column with overdue badge on item list"
```

---

## Self-Review

**Spec coverage (Phase 2 = M3–M5):**
- M3 search & filter (text + category/severity/status/owner) → Tasks 1, 2. ✓
- M4 dashboard (counts by severity/status/category, overdue and oldest-open panels) → Tasks 3, 4. ✓
- M5 ageing & review dates UI (days-until-review, overdue badge, overdue-only filter) → Tasks 2 (overdue-only filter) and 5 (review column/badge); `days_open` column and row highlighting already shipped in Phase 1. ✓

**Placeholder scan:** No TBD/TODO; every step has concrete code. ✓

**Type consistency:** `list_items` keyword-only filter signature is used identically by the list route (Task 2) and by `overdue_items` (Task 3). Enum values passed as query strings (`"HIGH"`, `"OPEN"`) match `Severity`/`Status` member values and are converted with `Severity(value)`/`Status(value)`. `count_by_severity`/`count_by_status` return dicts keyed by enum, matched in the template via `.get(s, 0)` over `list(Severity)`/`list(Status)`. `count_by_category` returns `(name, count)` tuples, consumed as `for name, count in category_counts`. Template filter values compare strings (`filters.category_id == c.id|string`) since query params arrive as strings. ✓
