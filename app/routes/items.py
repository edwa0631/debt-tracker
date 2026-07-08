import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app import repository as repo
from app.models import Severity, Status

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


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


def _parse_date(value: str | None):
    return date.fromisoformat(value) if value else None


@router.get("/items/new", response_class=HTMLResponse)
def new_item_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        request,
        "item_form.html",
        {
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


@router.get("/items/{item_id}/edit", response_class=HTMLResponse)
def edit_item_form(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = repo.get_item(db, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return templates.TemplateResponse(
        request,
        "item_form.html",
        {
            "item": item,
            "history": repo.get_item_history(db, item_id),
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
    fields = dict(
        title=title,
        description=description or None,
        category_id=category_id,
        severity=severity,
        status=status,
        owner=owner,
        review_date=_parse_date(review_date),
    )
    parsed_date_identified = _parse_date(date_identified)
    if parsed_date_identified is not None:
        fields["date_identified"] = parsed_date_identified
    updated = repo.update_item(db, item_id, **fields)
    if updated is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return RedirectResponse(url="/", status_code=303)


@router.post("/items/{item_id}/delete")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    repo.delete_item(db, item_id)
    return RedirectResponse(url="/", status_code=303)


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
