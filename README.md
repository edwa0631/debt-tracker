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
<img width="2383" height="1177" alt="Screenshot From 2026-07-08 15-38-51" src="https://github.com/user-attachments/assets/7c3bacc0-f50f-47ca-a3a4-b8e225d162ec" />

