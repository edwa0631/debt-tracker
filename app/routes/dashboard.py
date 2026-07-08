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
