from fastapi import FastAPI

from app.database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Security Debt Tracker")


@app.get("/health")
def health():
    return {"status": "ok"}
