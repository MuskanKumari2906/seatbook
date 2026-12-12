from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Booking, Event, Tier, WaitlistEntry


class BookingError(Exception):
    status_code = 400


class TierNotFound(BookingError):
    status_code = 404


class BookingNotFound(BookingError):
    status_code = 404


class NotOpenYet(BookingError):
    status_code = 403


class SoldOut(BookingError):
    status_code = 409


class AlreadyBooked(BookingError):
    status_code = 409


class HoldExpired(BookingError):
    status_code = 410


def _find_by_key(db: Session, key: str) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.idempotency_key == key))


def _take_seat(db: Session, tier_id: int) -> bool:
    """Check and decrement in one statement, so two requests can never take the same last seat."""
    result = db.execute(
        update(Tier).where(Tier.id == tier_id, Tier.available > 0).values(available=Tier.available - 1)
    )
    return result.rowcount == 1

def has_active_booking(db: Session, event_id: int, user_id: int) -> bool:
    return db.scalar(
        select(
            exists().where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
                Booking.status.in_(("held", "confirmed")),
            )
        )
    )


def _return_seats(db: Session, tier_id: int, count: int) -> None:
    """Freed seats go to the people waiting in line first. Only leftovers go back on sale."""
    event_id = db.scalar(select(Tier.event_id).where(Tier.id == tier_id))
    while count:
        entry = db.scalars(
            select(WaitlistEntry)
            .where(WaitlistEntry.tier_id == tier_id)
            .order_by(WaitlistEntry.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if entry is None:
            break
        db.delete(entry)
        if not has_active_booking(db, event_id, entry.user_id):  # skip people who already booked elsewhere
            db.add(Booking(
                event_id=event_id, tier_id=tier_id, user_id=entry.user_id, status="held",
                hold_expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.hold_seconds),
                idempotency_key=f"waitlist-{uuid4().hex}",
            ))
            count -= 1
    if count:
        db.execute(update(Tier).where(Tier.id == tier_id).values(available=Tier.available + count))

def release_expired_holds(db: Session) -> int:
    """Expire overdue holds and give their seats back, all in one transaction."""
    freed = db.execute(
        update(Booking)
        .where(Booking.status == "held", Booking.hold_expires_at <= datetime.now(timezone.utc))
        .values(status="expired")
        .returning(Booking.tier_id)
        .execution_options(synchronize_session=False)
    ).scalars().all()
    for tier_id, count in sorted(Counter(freed).items()):  # fixed lock order avoids deadlocks
        _return_seats(db, tier_id, count)
    db.commit()
    return len(freed)


def book_seat(db: Session, user_id: int, tier_id: int, idempotency_key: str) -> Booking:
    if existing := _find_by_key(db, idempotency_key):
        return existing

    row = db.execute(
        select(Tier, Event).join(Event, Tier.event_id == Event.id).where(Tier.id == tier_id)
    ).first()
    if row is None:
        raise TierNotFound("Ticket type not found")
    _, event = row
    now = datetime.now(timezone.utc)
    if now < event.opens_at:
        raise NotOpenYet("Booking has not opened yet")

    if not _take_seat(db, tier_id):
        # Seats may be tied up in expired holds the sweeper has not reached yet.
        if release_expired_holds(db) == 0 or not _take_seat(db, tier_id):
            raise SoldOut("Sold out")

    booking = Booking(
        event_id=event.id, tier_id=tier_id, user_id=user_id, status="held",
        hold_expires_at=now + timedelta(seconds=settings.hold_seconds),
        idempotency_key=idempotency_key,
    )
    db.add(booking)
    try:
        db.commit()  # seat decrement and booking insert are saved together
    except IntegrityError:
        db.rollback()  # undoes the decrement too, so the seat is not lost
        if existing := _find_by_key(db, idempotency_key):
            return existing
        raise AlreadyBooked("You already have a booking for this event")
    return booking


def confirm_booking(db: Session, user_id: int, booking_id: int) -> Booking:
    confirmed = db.execute(
        update(Booking)
        .where(
            Booking.id == booking_id, Booking.user_id == user_id,
            Booking.status == "held", Booking.hold_expires_at > datetime.now(timezone.utc),
        )
        .values(status="confirmed", hold_expires_at=None)
        .returning(Booking.id)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    db.commit()
    booking = db.get(Booking, booking_id, populate_existing=True)
    if booking is None or booking.user_id != user_id:
        raise BookingNotFound("Booking not found")
    if confirmed is None and booking.status != "confirmed":  # an already confirmed booking is fine
        raise HoldExpired("Your hold has expired or was cancelled")
    return booking


def cancel_booking(db: Session, user_id: int, booking_id: int) -> Booking:
    tier_id = db.execute(
        update(Booking)
        .where(Booking.id == booking_id, Booking.user_id == user_id, Booking.status.in_(("held", "confirmed")))
        .values(status="cancelled")
        .returning(Booking.tier_id)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if tier_id is not None:  # the seat goes to the next person in line, or back on sale, in the same transaction
        _return_seats(db, tier_id, 1)
    db.commit()
    booking = db.get(Booking, booking_id, populate_existing=True)
    if booking is None or booking.user_id != user_id:
        raise BookingNotFound("Booking not found")
    if tier_id is None and booking.status != "cancelled":
        raise BookingError(f"A booking that is {booking.status} cannot be cancelled")
    return booking