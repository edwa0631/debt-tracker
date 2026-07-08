from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app import repository as repo
from app.models import Severity, Status

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def list_items(request: Request, db: Session = Depends(get_db)):
    items = repo.list_items(db)
    return templates.TemplateResponse(
        "items_list.html", {"request": request, "items": items}
    )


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
