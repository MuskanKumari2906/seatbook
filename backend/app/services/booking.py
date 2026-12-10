from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking, Event, Tier


class BookingError(Exception):
    status_code = 400


class TierNotFound(BookingError):
    status_code = 404


class NotOpenYet(BookingError):
    status_code = 403


class SoldOut(BookingError):
    status_code = 409


class AlreadyBooked(BookingError):
    status_code = 409


def _find_by_key(db: Session, key: str) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.idempotency_key == key))


def book_seat(db: Session, user_id: int, tier_id: int, idempotency_key: str) -> Booking:
    # A retry of a request we already handled returns the same booking.
    if existing := _find_by_key(db, idempotency_key):
        return existing

    row = db.execute(
        select(Tier, Event).join(Event, Tier.event_id == Event.id).where(Tier.id == tier_id)
    ).first()
    if row is None:
        raise TierNotFound("Ticket type not found")
    tier, event = row
    if datetime.now(timezone.utc) < event.opens_at:
        raise NotOpenYet("Booking has not opened yet")

    # The key step: check and decrement in ONE statement, so no one can slip in between.
    taken = db.execute(
        update(Tier).where(Tier.id == tier_id, Tier.available > 0).values(available=Tier.available - 1)
    )
    if taken.rowcount == 0:
        raise SoldOut("Sold out")

    booking = Booking(
        event_id=event.id, tier_id=tier_id, user_id=user_id,
        status="confirmed", idempotency_key=idempotency_key,
    )
    db.add(booking)
    try:
        db.commit()  # seat decrement and booking insert are saved together
    except IntegrityError:
        db.rollback()  # undoes the decrement too, so the seat is not lost
        if existing := _find_by_key(db, idempotency_key):
            return existing  # two identical requests arrived at the same moment
        raise AlreadyBooked("You already have a booking for this event")
    return booking