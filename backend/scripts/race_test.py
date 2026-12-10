from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from sqlalchemy import delete, func, select, update

from app.database import SessionLocal
from app.models import Booking, Tier, User
from app.services.booking import BookingError, book_seat


def attempt(user_id: int, tier_id: int) -> str:
    with SessionLocal() as db:  # each thread gets its own session, like a real request
        try:
            book_seat(db, user_id, tier_id, uuid4().hex)
            return "booked"
        except BookingError as e:
            return type(e).__name__


with SessionLocal() as db:  # reset to a clean state
    tier_id = db.scalars(select(Tier.id)).first()
    db.execute(delete(Booking))
    db.execute(update(Tier).values(available=Tier.total))
    db.commit()
    user_ids = db.scalars(select(User.id)).all()

with ThreadPoolExecutor(max_workers=50) as pool:  # 50 requests running at once
    results = Counter(pool.map(lambda uid: attempt(uid, tier_id), user_ids))

with SessionLocal() as db:
    left = db.scalar(select(Tier.available).where(Tier.id == tier_id))
    saved = db.scalar(select(func.count()).select_from(Booking))

print(results, "| seats left:", left, "| bookings in DB:", saved)