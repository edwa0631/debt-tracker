# Security Debt Tracker — Change History, CSV Export & Polish Plan (Phase 3, M6–M8)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a lightweight change history (status/severity changes) with a per-item timeline, CSV export of the filtered item list, and the final README/polish that makes this portfolio-ready.

**Architecture:** Add an `ItemHistory` model; extend `repository.update_item` to record status/severity transitions and add `get_item_history`; surface the timeline on the edit page; add a CSV export route that reuses the Phase 2 filter parameters; write the README. Routes stay thin; all query and change-logging logic stays in `app/repository.py`.

**Tech Stack:** Same as Phases 1–2 — FastAPI, Jinja2, SQLAlchemy, SQLite, pytest. CSV via the standard-library `csv` module.

**Base branch:** This plan is built on `phase-2-dashboard` (Phases 1 + 2). It depends on `repo.list_items(...)` filters, the item edit route, and the enums from `app/models.py`.

## Global Constraints

- Change logging is explicit inside `update_item` (no ORM event magic), and only tracks `status` and `severity`.
- History values are stored as the enum `.value` strings (e.g. `"OPEN"`, `"HIGH"`).
- New `item_history` table is created by the existing `Base.metadata.create_all` — no Alembic in this phase.
- CSV export reuses the exact filter params of `GET /` so the export always matches what the user sees.
- Every task ends green and is committed.

## File Structure

- Modify `app/models.py` — add `ItemHistory`.
- Modify `app/repository.py` — log tracked-field changes in `update_item`; add `get_item_history`.
- Modify `app/routes/items.py` — pass history to the edit page; add `GET /export.csv`.
- Modify `app/templates/item_form.html` — render the history timeline.
- Modify `app/templates/items_list.html` — add an "Export CSV" link preserving filters.
- Create `README.md`.
- Modify `tests/test_models.py`, `tests/test_repository.py`, `tests/test_items_routes.py`; create `tests/test_export.py`.

---

### Task 1: ItemHistory model

**Files:** Modify `app/models.py`; modify `tests/test_models.py`.

**Interfaces:**
- Produces `ItemHistory(id, item_id FK -> security_debt_items.id, changed_at datetime default now, field str, old_value str|None, new_value str|None)`.

- [ ] **Step 1: Add a failing test to `tests/test_models.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_models.py::test_item_history_row -v`
Expected: FAIL — `cannot import name 'ItemHistory'`.

- [ ] **Step 3: Add the model to `app/models.py`**

Append after `SecurityDebtItem`:

```python
class ItemHistory(Base):
    __tablename__ = "item_history"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("security_debt_items.id"), nullable=False)
    changed_at = Column(DateTime, default=_utcnow)
    field = Column(String, nullable=False)
    old_value = Column(String, nullable=True)
    new_value = Column(String, nullable=True)
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_models.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/models.py tests/test_models.py
git commit -m "feat: add ItemHistory model for change tracking"
```

---

### Task 2: Log status/severity changes + history query

**Files:** Modify `app/repository.py`; modify `tests/test_repository.py`.

**Interfaces:**
- `update_item(db, item_id, **fields)` — unchanged signature and return, but now: for each of `status` and `severity` present in `fields` whose new value differs from the current value, insert an `ItemHistory` row (`old_value`/`new_value` are the enum `.value` strings) before applying updates. No row is written when the value is unchanged or the field isn't in `fields`.
- `get_item_history(db, item_id) -> list[ItemHistory]` — newest first.

- [ ] **Step 1: Add failing tests to `tests/test_repository.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_repository.py -k "logs_status or no_change_logs or severity_and_status" -v`
Expected: FAIL — `get_item_history` missing / no rows logged.

- [ ] **Step 3: Update `app/repository.py`**

Add `ItemHistory` to the models import line so it reads:
`from app.models import Category, ItemHistory, SecurityDebtItem, Severity, Status`

Replace the existing `update_item` with:

```python
_TRACKED_FIELDS = ("status", "severity")


def update_item(db: Session, item_id: int, **fields):
    item = get_item(db, item_id)
    if item is None:
        return None
    for field in _TRACKED_FIELDS:
        if field not in fields:
            continue
        old = getattr(item, field)
        new = fields[field]
        if old != new:
            db.add(
                ItemHistory(
                    item_id=item.id,
                    field=field,
                    old_value=old.value if old is not None else None,
                    new_value=new.value if new is not None else None,
                )
            )
    for key, value in fields.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item
```

Append a history query:

```python
def get_item_history(db: Session, item_id: int):
    return (
        db.query(ItemHistory)
        .filter(ItemHistory.item_id == item_id)
        .order_by(ItemHistory.changed_at.desc(), ItemHistory.id.desc())
        .all()
    )
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_repository.py -v`
Expected: PASS (all repository tests).

- [ ] **Step 5: Commit**

```bash
git add app/repository.py tests/test_repository.py
git commit -m "feat: log status/severity changes and expose item history"
```

---

### Task 3: Show history timeline on the edit page

**Files:** Modify `app/routes/items.py`; modify `app/templates/item_form.html`; modify `tests/test_items_routes.py`.

**Interfaces:** `GET /items/{item_id}/edit` context gains `history` (list of `ItemHistory`, newest first). The edit template renders a timeline when history exists.

- [ ] **Step 1: Add a failing test to `tests/test_items_routes.py`**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_items_routes.py::test_edit_page_shows_history -v`
Expected: FAIL — "Change history" not present.

- [ ] **Step 3: Add history to the edit route context in `app/routes/items.py`**

In `edit_item_form`, add `"history": repo.get_item_history(db, item_id),` to the context dict (e.g. right after the `"item": item,` entry).

- [ ] **Step 4: Add the timeline to `app/templates/item_form.html`**

Append before the final `{% endblock %}`:

```html
{% if item and history %}
<h3>Change history</h3>
<ul class="history">
    {% for h in history %}
    <li>
        <span class="when">{{ h.changed_at.strftime("%Y-%m-%d %H:%M") }}</span>
        <strong>{{ h.field }}</strong>: {{ h.old_value }} &rarr; {{ h.new_value }}
    </li>
    {% endfor %}
</ul>
{% endif %}
```

- [ ] **Step 5: Add history styling to `app/static/style.css`**

Append:

```css
ul.history { list-style: none; padding: 0; max-width: 480px; }
ul.history li { padding: 0.4rem 0; border-bottom: 1px solid #eee; }
ul.history .when { color: #777; font-size: 0.85rem; margin-right: 0.6rem; }
```

- [ ] **Step 6: Run to verify pass**

Run: `pytest tests/test_items_routes.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add app/routes/items.py app/templates/item_form.html app/static/style.css tests/test_items_routes.py
git commit -m "feat: show change-history timeline on the edit page"
```

---

### Task 4: CSV export of the filtered list

**Files:** Modify `app/routes/items.py`; modify `app/templates/items_list.html`; create `tests/test_export.py`.

**Interfaces:** `GET /export.csv` accepts the same optional filter params as `GET /` (`search`, `category_id`, `severity`, `status`, `owner`, `overdue_only`) and returns a `text/csv` attachment named `security_debt.csv` with one header row and one row per matching item. The list page gets an "Export CSV" link that carries the current filter query string.

- [ ] **Step 1: Create failing test `tests/test_export.py`**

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


def _seed(client):
    db = client._session_factory()
    category = repo.create_category(db, "Missing MFA")
    repo.create_item(db, title="High gap", category_id=category.id,
                     owner="Sec", severity=Severity.HIGH, status=Status.OPEN)
    repo.create_item(db, title="Low gap", category_id=category.id,
                     owner="Sec", severity=Severity.LOW, status=Status.OPEN)
    db.close()


def test_export_returns_csv(client):
    _seed(client)
    response = client.get("/export.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    body = response.text
    assert "Title" in body.splitlines()[0]
    assert "High gap" in body
    assert "Low gap" in body


def test_export_respects_filter(client):
    _seed(client)
    body = client.get("/export.csv?severity=HIGH").text
    assert "High gap" in body
    assert "Low gap" not in body
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_export.py -v`
Expected: FAIL — `/export.csv` returns 404.

- [ ] **Step 3: Add the export route to `app/routes/items.py`**

Add these imports at the top (merge with existing lines):

```python
import csv
import io

from fastapi.responses import Response
```

Append the route:

```python
@router.get("/export.csv")
def export_csv(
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
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "Title", "Description", "Category", "Severity", "Status", "Owner",
        "Date identified", "Review date", "Days open", "Overdue",
    ])
    for item in items:
        writer.writerow([
            item.title,
            item.description or "",
            item.category.name,
            item.severity.value,
            item.status.value,
            item.owner,
            item.date_identified.isoformat(),
            item.review_date.isoformat() if item.review_date else "",
            item.days_open,
            "yes" if item.is_overdue else "no",
        ])
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=security_debt.csv"},
    )
```

- [ ] **Step 4: Add the export link to `app/templates/items_list.html`**

Immediately after the closing `</form>` of the filter bar, add:

```html
<p><a class="btn" href="/export.csv?{{ request.url.query }}">Export CSV</a></p>
```

- [ ] **Step 5: Run to verify pass**

Run: `pytest -v`
Expected: PASS (whole suite).

- [ ] **Step 6: Commit**

```bash
git add app/routes/items.py app/templates/items_list.html tests/test_export.py
git commit -m "feat: add CSV export of the filtered item list"
```

---

### Task 5: README and final polish

**Files:** Create `README.md`.

**Interfaces:** None (documentation). Deliverable is a complete README describing the app, how to run it, the stack, structure, testing, and deferred future work.

- [ ] **Step 1: Create `README.md`**

```markdown
# Security Debt Tracker

A small web app for tracking **security debt** — risks that aren't necessarily
active vulnerabilities but still carry ongoing exposure: outdated systems,
missing MFA, legacy applications, expired certificates, temporary firewall
rules, and formally accepted security exceptions.

Security teams often track these in spreadsheets, which makes ownership,
ageing, and remediation progress hard to see. This app replaces the
spreadsheet with a live, queryable picture: what's overdue, what's ageing,
who owns what, and how the risk is distributed.

## Features

- Dashboard: totals, overdue count, and breakdowns by severity, status, and category
- Create / edit / delete security debt items
- Severity (Low / Medium / High / Critical) and status
  (Open / In progress / Accepted risk / Remediated / Closed) tracking
- Owners and managed categories
- Search and filtering (title, category, severity, status, owner, overdue-only)
- Live ageing: days open and days-until-review, with overdue items flagged
- Lightweight change history for status and severity changes
- CSV export of the filtered list

## Tech stack

Python, FastAPI, Jinja2 templates, SQLAlchemy, SQLite, pytest.

## Running locally

```bash
pip install -r requirements.txt
python seed.py                    # loads demo categories + items (idempotent)
uvicorn app.main:app --reload     # http://127.0.0.1:8000/dashboard
```

## Testing

```bash
pytest -q
```

## Project structure

```
app/
  main.py          app wiring
  database.py      engine + session
  models.py        SQLAlchemy models + enums + ageing properties
  repository.py    all query / aggregation / change-logging logic
  routes/          items, categories, dashboard
  templates/       Jinja pages
  static/          CSS
seed.py            demo data
tests/             pytest suite
docs/              design spec + implementation plans
```

## Design notes

Routes stay thin — every query, aggregation, and change-logging decision lives
in `repository.py`, which keeps that logic independently testable. Dates use
`date` (not `datetime`) so ageing is pure date arithmetic. Enums are defined
once in Python so the database, forms, and display never drift.

## Deferred (future work)

- Authentication, user accounts, and roles/permissions
- Full field-level audit history with diffs (current history covers status/severity)
- Email / Slack notifications for overdue reviews
- PDF and scheduled reports
- Multi-team / multi-tenant support
- File attachments (evidence, screenshots)
- Auto-ingestion integrations (e.g. pulling certificate expiry automatically)
- Quantified risk scoring (likelihood x impact)

## Screenshots

_Add screenshots of the dashboard and item list here (e.g. `docs/img/dashboard.png`)._
```

- [ ] **Step 2: Verify the full suite is green**

Run: `pytest -q`
Expected: PASS (whole suite).

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add project README with features, usage, and future work"
```

---

## Self-Review

**Spec coverage (Phase 3 = M6–M8):**
- M6 change history (log status/severity changes; per-item timeline) → Tasks 1, 2, 3. ✓
- M7 CSV export of the filtered list → Task 4. ✓
- M8 tests + README + polish → tests accompany every task; README → Task 5. ✓

**Placeholder scan:** The README's "Screenshots" line is an intentional author instruction for a human to add image files, not an unfinished code step; all code steps contain complete content. No TBD/TODO in code. ✓

**Type consistency:** `update_item` keeps its `(db, item_id, **fields)` signature and existing callers (routes in Task 3 of Phase 1, unchanged) still work; history rows store enum `.value` strings, matching the assertions (`"OPEN"`, `"IN_PROGRESS"`). `get_item_history` returns `ItemHistory` rows consumed in the template via `.changed_at`, `.field`, `.old_value`, `.new_value`. The export route's filter parsing mirrors the Phase 2 list route exactly (same param names, same `Severity(...)`/`Status(...)` conversion), so filtered exports match the list. `request.url.query` is available in the list template because the list route renders with the request-first `TemplateResponse` signature. ✓
