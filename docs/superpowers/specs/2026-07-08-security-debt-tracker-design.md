# Security Debt Tracker — Design (MVP)

**Date:** 2026-07-08
**Status:** Approved — ready for implementation planning

## Purpose

An application to help a security team track **security debt** — risks that are
not necessarily active vulnerabilities but still carry ongoing exposure:
outdated systems, missing MFA, legacy applications, expired certificates,
temporary firewall rules, and formally accepted security exceptions.

Teams often track these in spreadsheets, which makes ownership, ageing, risk,
and remediation progress hard to see. The value of this app over a spreadsheet
is the **computed, always-current picture**: what is overdue, what is ageing,
who owns what, and what the risk distribution looks like right now.

This build is a **learning / portfolio project**. It is optimised for clean,
readable code and a demoable dashboard, not for enterprise concerns.

## Scope decisions

- **Primary purpose:** learning / portfolio piece.
- **Authentication:** none in the MVP. Treated as a single-team internal tool.
  "Owner" is a plain text field, not a user account.
- **Change history:** a *lightweight* version is included in the MVP (logging
  status and severity changes only), kept isolated from the main edit path.

## Tech stack

- **Backend:** Python + FastAPI
- **Views:** server-rendered Jinja2 templates (optional HTMX for interactivity)
- **Database:** SQLite
- **ORM:** SQLAlchemy
- **Testing:** pytest

Rationale: fastest path to a complete, polished app for an intern-level
timeline. The backend is structured API-style so a React frontend could be
added later without rewriting the core.

## MVP scope

**In the MVP:**
- Create / edit / delete a security debt item
- List view showing key fields at a glance
- Per-item fields: title, description, category, severity, owner,
  date identified, next review date, status
- Dashboard: counts by severity / status / category, plus "overdue for review"
  and "oldest open items" panels
- Search (text on title) and filtering (category, severity, status, owner)
- Live ageing: `days_open` and `days_until_review`, with overdue items flagged
- Categories managed as a real lookup table (add / rename)
- Lightweight change history (status and severity changes, per-item timeline)
- CSV export of the filtered list

**Deliberately deferred (future work):**
- Real authentication, user accounts, roles / permissions
- Full field-level audit history with diffs
- Email / Slack notifications for overdue reviews
- PDF report generation and scheduled reports
- Multi-team / multi-tenant support
- File attachments (evidence, screenshots)
- Auto-ingestion integrations (e.g. pulling certificate expiry automatically)
- Quantified risk scoring (likelihood x impact)

## Architecture

Layered structure so each file stays focused and the interesting logic is
independently testable. Routes stay thin; query and aggregation logic lives in
the repository layer.

```
app/
  main.py          # app wiring, startup
  database.py      # engine + session
  models.py        # SQLAlchemy models + Enums
  repository.py    # all query / aggregation logic (kept out of routes)
  routes/
    items.py       # CRUD endpoints
    dashboard.py   # summary / aggregation endpoint
    categories.py  # manage the category lookup
  templates/       # Jinja pages
  static/          # CSS
seed.py            # seed categories + demo data
tests/
```

## Database structure

### `categories`
| column | type | notes |
|--------|------|-------|
| id     | int PK | |
| name   | text | unique, not null |

### `security_debt_items`
| column          | type | notes |
|-----------------|------|-------|
| id              | int PK | |
| title           | text | not null |
| description     | text | nullable |
| category_id     | int FK -> categories.id | not null |
| severity        | enum | LOW / MEDIUM / HIGH / CRITICAL |
| status          | enum | OPEN / IN_PROGRESS / ACCEPTED_RISK / REMEDIATED / CLOSED |
| owner           | text | not null (plain text in MVP) |
| date_identified | date | not null, defaults to today |
| review_date     | date | nullable (next review due) |
| created_at      | datetime | |
| updated_at      | datetime | |

### `item_history`
| column     | type | notes |
|------------|------|-------|
| id         | int PK | |
| item_id    | int FK -> security_debt_items.id | |
| changed_at | datetime | |
| field      | text | "status" or "severity" |
| old_value  | text | |
| new_value  | text | |

Written only when status or severity changes.

### Enums (defined in Python so DB / forms / display never drift)
- **Severity:** LOW, MEDIUM, HIGH, CRITICAL
- **Status:** OPEN, IN_PROGRESS, ACCEPTED_RISK, REMEDIATED, CLOSED
  (`ACCEPTED_RISK` represents a knowingly accepted security exception.)

### Computed live (never stored)
- `days_open` = today − date_identified
- `days_until_review` = review_date − today (negative means overdue)
- `is_overdue` = review_date has passed AND status not in (REMEDIATED, CLOSED)

## Milestones (each one shippable on its own)

- **M0 — Setup:** git repo, FastAPI skeleton, SQLite, base template, hello-dashboard page.
- **M1 — Data model + seed:** tables, enums, `seed.py` with categories + realistic demo items.
- **M2 — CRUD:** create / list / edit / delete items with forms + validation.
- **M3 — Search & filter:** text search + category / severity / status / owner filters.
- **M4 — Dashboard:** counts by severity / status / category + "overdue" and "oldest open" panels.
- **M5 — Ageing & review dates:** live `days_open` / overdue logic, visual flagging.
- **M6 — Change history:** log status / severity changes; per-item timeline view.
- **M7 — CSV export + styling:** export filtered list; make the dashboard demo-ready.
- **M8 — Tests + README:** unit tests for repository logic; README with screenshots + future-work section.

## Technical challenges to watch

- **Dates & ageing:** use `date` (not `datetime`) to avoid timezone pain; ageing is pure date arithmetic.
- **Composable filters:** build one query from several *optional* filters via incremental query building in the repository, avoiding conditional soup.
- **Aggregation without N+1:** dashboard counts via `GROUP BY`, not Python loops over rows.
- **History without clutter:** log changes explicitly in the update path (not magic ORM events) — more readable and testable.
- **Migrations:** start with `create_all` + seed for simplicity; Alembic is the "proper" later upgrade.
- **Scope creep:** every deferred feature stays deferred until M8 ships.
