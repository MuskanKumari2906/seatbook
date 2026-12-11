from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.routers import auth, bookings, clubs, events

from app.database import get_db, redis_client

app = FastAPI(title="SeatBook")
app.include_router(auth.router)
app.include_router(bookings.router)
app.include_router(clubs.router)
app.include_router(events.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"db": "ok", "redis": redis_client.ping()}