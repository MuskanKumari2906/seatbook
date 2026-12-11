from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import require_role
from app.models import Booking, Event, Tier, User
from datetime import datetime, timezone

router = APIRouter(prefix="/events", tags=["events"])


class TierCreate(BaseModel):
    name: str = Field(min_length=1)
    total: int = Field(gt=0)


class EventCreate(BaseModel):
    title: str = Field(min_length=1)
    venue: str = Field(min_length=1)
    starts_at: AwareDatetime
    opens_at: AwareDatetime
    tiers: list[TierCreate] = Field(min_length=1)

    @model_validator(mode="after")
    def check_times(self):
        if self.opens_at >= self.starts_at:
            raise ValueError("opens_at must be before starts_at")
        if self.starts_at <= datetime.now(timezone.utc):
            raise ValueError("starts_at must be in the future")
        return self


class TierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    total: int
    available: int


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    club_id: int
    title: str
    venue: str
    starts_at: AwareDatetime
    opens_at: AwareDatetime
    tiers: list[TierOut]


class AttendeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    booking_id: int
    name: str
    email: str
    tier_id: int
    status: str


@router.post("", response_model=EventOut, status_code=201)
def create_event(
    body: EventCreate,
    user: User = Depends(require_role("organiser")),
    db: Session = Depends(get_db),
):
    if user.club_id is None:
        raise HTTPException(status_code=403, detail="You do not belong to a club")
    event = Event(
        club_id=user.club_id,  # always from the logged-in user, never from the request body
        title=body.title,
        venue=body.venue,
        starts_at=body.starts_at,
        opens_at=body.opens_at,
        tiers=[Tier(name=t.name, total=t.total, available=t.total) for t in body.tiers],
    )
    db.add(event)
    db.commit()
    return event


@router.get("", response_model=list[EventOut])
def list_events(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Event)
        .where(Event.starts_at > func.now())
        .options(selectinload(Event.tiers))
        .order_by(Event.starts_at)
        .limit(limit)
        .offset(offset)
    )
    return db.scalars(stmt).all()


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = db.scalar(select(Event).where(Event.id == event_id).options(selectinload(Event.tiers)))
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.get("/{event_id}/bookings", response_model=list[AttendeeOut])
def list_attendees(
    event_id: int,
    user: User = Depends(require_role("organiser")),
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)
    if event is None or event.club_id != user.club_id:
        raise HTTPException(status_code=404, detail="Event not found")  # 404, not 403: don't reveal it exists
    return db.execute(
        select(
            Booking.id.label("booking_id"), User.name, User.email, Booking.tier_id, Booking.status
        )
        .join(User, Booking.user_id == User.id)
        .where(Booking.event_id == event_id)
        .order_by(Booking.id)
    ).all()