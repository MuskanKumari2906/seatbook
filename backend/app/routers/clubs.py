from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_role
from app.models import Club, User

router = APIRouter(prefix="/clubs", tags=["clubs"])


class ClubCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)


class ClubOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    approved: bool


@router.post("", response_model=ClubOut, status_code=201)
def request_club(body: ClubCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.club_id is not None:
        raise HTTPException(status_code=409, detail="You already belong to a club")
    club = Club(name=body.name.strip())
    db.add(club)
    try:
        db.flush()  # sends the INSERT now, so a duplicate name fails here and club.id is filled
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A club with this name already exists")
    user.club_id = club.id
    db.commit()
    return club


@router.get("", response_model=list[ClubOut])
def list_approved_clubs(db: Session = Depends(get_db)):
    return db.scalars(select(Club).where(Club.approved).order_by(Club.name)).all()


@router.get("/pending", response_model=list[ClubOut])
def list_pending_clubs(_: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return db.scalars(select(Club).where(~Club.approved).order_by(Club.id)).all()


@router.post("/{club_id}/approve", response_model=ClubOut)
def approve_club(club_id: int, _: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    club = db.get(Club, club_id)
    if club is None:
        raise HTTPException(status_code=404, detail="Club not found")
    club.approved = True
    db.execute(
        update(User).where(User.club_id == club.id, User.role == "student").values(role="organiser")
    )
    db.commit()
    return club