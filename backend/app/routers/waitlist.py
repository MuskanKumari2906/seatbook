from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.services.waitlist import join_waitlist, leave_waitlist, waitlist_position

router = APIRouter(prefix="/tiers/{tier_id}/waitlist", tags=["waitlist"])


class WaitlistOut(BaseModel):
    tier_id: int
    position: int


@router.post("", response_model=WaitlistOut, status_code=201)
def join(tier_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return WaitlistOut(tier_id=tier_id, position=join_waitlist(db, user.id, tier_id))


@router.get("", response_model=WaitlistOut)
def my_position(tier_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return WaitlistOut(tier_id=tier_id, position=waitlist_position(db, user.id, tier_id))


@router.delete("", status_code=204)
def leave(tier_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    leave_waitlist(db, user.id, tier_id)