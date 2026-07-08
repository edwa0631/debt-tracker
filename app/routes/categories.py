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
