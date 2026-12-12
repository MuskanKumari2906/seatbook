from datetime import datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, UniqueConstraint, func


class Base(DeclarativeBase):
    """Every model inherits from this, so SQLAlchemy knows which classes are tables."""


class Timestamped:
    """Mixin: adds a created_at column to any table that includes it."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Club(Timestamped, Base):
    __tablename__ = "clubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    approved: Mapped[bool] = mapped_column(default=False)


class User(Timestamped, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('student', 'organiser', 'admin')"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(default="student")
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id"))


class Event(Timestamped, Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    title: Mapped[str]
    venue: Mapped[str]
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tiers: Mapped[list["Tier"]] = relationship(order_by="Tier.id")


class Tier(Base):
    __tablename__ = "tiers"
    __table_args__ = (CheckConstraint("available >= 0 AND available <= total"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    name: Mapped[str]
    total: Mapped[int]
    available: Mapped[int]


class Booking(Timestamped, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("status IN ('held', 'confirmed', 'cancelled', 'expired')"),
        # one active (held or confirmed) booking per student per event
        Index("one_active_booking", "event_id", "user_id", unique=True,
              postgresql_where="status IN ('held', 'confirmed')"),
        Index("ix_bookings_active_holds", "hold_expires_at", postgresql_where="status = 'held'"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    tier_id: Mapped[int] = mapped_column(ForeignKey("tiers.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(default="held")
    idempotency_key: Mapped[str] = mapped_column(unique=True)
    ticket_code: Mapped[str] = mapped_column(unique=True, default=lambda: uuid4().hex)
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

class WaitlistEntry(Timestamped, Base):
    __tablename__ = "waitlist_entries"
    __table_args__ = (UniqueConstraint("tier_id", "user_id"),)  # one place in line per student per tier

    id: Mapped[int] = mapped_column(primary_key=True)
    tier_id: Mapped[int] = mapped_column(ForeignKey("tiers.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))