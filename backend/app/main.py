import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db, redis_client
from app.routers import auth, bookings, clubs, events, waitlist
from app.services.booking import BookingError
from app.tasks import sweep_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    sweeper = asyncio.create_task(sweep_loop())  # starts when the server starts
    yield
    sweeper.cancel()  # stops when the server stops


app = FastAPI(title="SeatBook", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(clubs.router)
app.include_router(events.router)
app.include_router(bookings.router)
app.include_router(waitlist.router)


@app.exception_handler(BookingError)
async def booking_error_handler(request: Request, exc: BookingError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"db": "ok", "redis": redis_client.ping()}