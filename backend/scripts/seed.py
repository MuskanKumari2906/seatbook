from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models import Club, Event, Tier, User

now = datetime.now(timezone.utc)

with SessionLocal() as db:
    club = Club(name="Coding Club", approved=True)
    db.add(club)
    db.flush()  # sends the insert so club.id gets its value, without committing yet

    event = Event(
        club_id=club.id, title="Hackathon Kickoff", venue="Main Auditorium",
        starts_at=now + timedelta(days=7), opens_at=now - timedelta(hours=1),
    )
    db.add(event)
    db.add_all(
        User(name=f"Student {i}", email=f"student{i}@test.com", password_hash="x")
        for i in range(1, 201)
    )
    db.flush()

    tier = Tier(event_id=event.id, name="General", total=10, available=10)
    db.add(tier)
    db.commit()
    print(f"Created tier id={tier.id} with 10 seats and 200 students")