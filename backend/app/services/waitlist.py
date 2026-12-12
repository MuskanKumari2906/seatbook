from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Tier, WaitlistEntry
from app.services.booking import AlreadyBooked, BookingError, TierNotFound, has_active_booking


class SeatsAvailable(BookingError):
    status_code = 409


class NotOnWaitlist(BookingError):
    status_code = 404


def _position(db: Session, entry: WaitlistEntry) -> int:
    return db.scalar(
        select(func.count()).select_from(WaitlistEntry).where(
            WaitlistEntry.tier_id == entry.tier_id, WaitlistEntry.id <= entry.id
        )
    )


def _find(db: Session, user_id: int, tier_id: int) -> WaitlistEntry | None:
    return db.scalar(
        select(WaitlistEntry).where(WaitlistEntry.tier_id == tier_id, WaitlistEntry.user_id == user_id)
    )


def join_waitlist(db: Session, user_id: int, tier_id: int) -> int:
    tier = db.get(Tier, tier_id)
    if tier is None:
        raise TierNotFound("Ticket type not found")
    if tier.available > 0:
        raise SeatsAvailable("Seats are available, book directly")
    if has_active_booking(db, tier.event_id, user_id):
        raise AlreadyBooked("You already have a booking for this event")
    entry = WaitlistEntry(tier_id=tier_id, user_id=user_id)
    db.add(entry)
    try:
        db.commit()
    except IntegrityError:  # already in line: joining twice is harmless
        db.rollback()
        entry = _find(db, user_id, tier_id)
    return _position(db, entry)


def waitlist_position(db: Session, user_id: int, tier_id: int) -> int:
    entry = _find(db, user_id, tier_id)
    if entry is None:
        raise NotOnWaitlist("You are not on this waitlist")
    return _position(db, entry)


def leave_waitlist(db: Session, user_id: int, tier_id: int) -> None:
    db.execute(
        delete(WaitlistEntry).where(WaitlistEntry.tier_id == tier_id, WaitlistEntry.user_id == user_id)
    )
    db.commit()