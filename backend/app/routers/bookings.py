from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Booking, User
from app.services.booking import book_seat, cancel_booking, confirm_booking

router = APIRouter(prefix="/bookings", tags=["bookings"])


class BookingRequest(BaseModel):
    tier_id: int


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    tier_id: int
    status: str
    ticket_code: str
    hold_expires_at: AwareDatetime | None


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(
    body: BookingRequest,
    idempotency_key: str = Header(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return book_seat(db, user.id, body.tier_id, idempotency_key)


@router.get("/me", response_model=list[BookingOut])
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Booking).where(Booking.user_id == user.id).order_by(Booking.id.desc())).all()


@router.post("/{booking_id}/confirm", response_model=BookingOut)
def confirm(booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return confirm_booking(db, user.id, booking_id)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel(booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return cancel_booking(db, user.id, booking_id)