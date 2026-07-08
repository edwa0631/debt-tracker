from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routes import items, categories, dashboard

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Security Debt Tracker")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(items.router)
app.include_router(categories.router)
app.include_router(dashboard.router)


@app.get("/health")
def health():
    return {"status": "ok"}
