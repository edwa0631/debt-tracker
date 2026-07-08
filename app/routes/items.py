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
