from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.booking import BookingError, book_seat

router = APIRouter(prefix="/bookings", tags=["bookings"])


class BookingRequest(BaseModel):
    tier_id: int
    user_id: int  # temporary: after we add login, this will come from the auth token


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tier_id: int
    status: str
    ticket_code: str


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(
    body: BookingRequest,
    idempotency_key: str = Header(),
    db: Session = Depends(get_db),
):
    try:
        return book_seat(db, body.user_id, body.tier_id, idempotency_key)
    except BookingError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))