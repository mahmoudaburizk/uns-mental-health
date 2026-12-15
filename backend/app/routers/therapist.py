"""Therapist review of risk flags (FR-16..FR-18).

Privacy rule: a therapist sees only the session that contains the flagged message,
and the user only by anon_alias - never email or display name.
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import FlagStatus, RiskFlag, Role, User
from app.schemas import FlagDetailOut, FlagQueueOut, FlagSummaryOut, FlagUpdateIn, MessageOut
from app.security import require_role

# All endpoints here start with /api/therapist and need the therapist role.
router = APIRouter(prefix="/api/therapist", tags=["therapist"])
current_therapist = require_role(Role.THERAPIST)


# Short view of a case: the user appears only by alias, never name or email.
def _summary(flag: RiskFlag) -> dict:
    msg = flag.message
    owner = msg.session.user
    return dict(
        id=flag.id, status=flag.status, source=flag.source, session_id=msg.session_id,
        user_alias=owner.anon_alias, user_language=owner.language,
        trigger_excerpt=msg.content[:200], therapist_id=flag.therapist_id,
        created_at=flag.created_at, reviewed_at=flag.reviewed_at,
    )


# Load a case or answer 404.
def _get_flag(db: Session, flag_id: int) -> RiskFlag:
    flag = db.get(RiskFlag, flag_id)
    if flag is None:
        raise HTTPException(status_code=404, detail="Flag not found")
    return flag


@router.get("/queue", response_model=FlagQueueOut)
def queue(_: User = Depends(current_therapist), db: Session = Depends(get_db)):
    """Open cases at a glance. The web app polls this every 30 s to alert the therapist."""
    is_open = RiskFlag.status == FlagStatus.OPEN
    count, oldest, newest = db.execute(
        select(func.count(RiskFlag.id), func.min(RiskFlag.created_at), func.max(RiskFlag.id)).where(is_open)
    ).one()
    deadline = datetime.now(timezone.utc) - timedelta(minutes=settings.flag_response_target_minutes)
    overdue = db.scalar(select(func.count(RiskFlag.id)).where(is_open, RiskFlag.created_at < deadline))
    return FlagQueueOut(
        open_count=count, overdue_count=overdue or 0, oldest_open_at=oldest, newest_open_id=newest,
        target_minutes=settings.flag_response_target_minutes,
    )


# GET /api/therapist/flags: the list of cases (open ones by default).
@router.get("/flags", response_model=List[FlagSummaryOut])
def list_flags(
    status: Optional[FlagStatus] = FlagStatus.OPEN,
    _: User = Depends(current_therapist),
    db: Session = Depends(get_db),
):
    """Default: open flags, oldest first (first in, first helped)."""
    q = select(RiskFlag).order_by(RiskFlag.id)
    if status is not None:
        q = q.where(RiskFlag.status == status)
    return [FlagSummaryOut(**_summary(f)) for f in db.scalars(q)]


# GET /api/therapist/flags/{id}: one case with the full conversation it came from.
@router.get("/flags/{flag_id}", response_model=FlagDetailOut)
def get_flag(flag_id: int, _: User = Depends(current_therapist), db: Session = Depends(get_db)):
    flag = _get_flag(db, flag_id)
    return FlagDetailOut(
        **_summary(flag),
        trigger_message_id=flag.message_id,
        therapist_reply=flag.therapist_reply,
        messages=[MessageOut.model_validate(m) for m in flag.message.session.messages],
    )


# PATCH /api/therapist/flags/{id}: save the therapist's reply and change the status.
@router.patch("/flags/{flag_id}", response_model=FlagDetailOut)
def update_flag(
    flag_id: int,
    data: FlagUpdateIn,
    therapist: User = Depends(current_therapist),
    db: Session = Depends(get_db),
):
    flag = _get_flag(db, flag_id)
    if data.reply is not None and data.reply.strip():
        flag.therapist_reply = data.reply.strip()
    flag.status = data.status
    flag.therapist_id = therapist.id
    if flag.reviewed_at is None:
        flag.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return get_flag(flag_id, therapist, db)
