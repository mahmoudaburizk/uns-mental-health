"""Account endpoints: profile/language, delete account, my therapist replies (FR-03, FR-14, FR-15)."""
from typing import List

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChatSession, Message, RiskFlag, Role, User
from app.schemas import MyFlagOut, ProfileUpdateIn, UserOut
from app.security import get_current_user, require_role

# All endpoints here start with /api/users.
router = APIRouter(prefix="/api/users", tags=["account"])


# PATCH /api/users/me: change display name or language.
@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.display_name is not None:
        user.display_name = data.display_name.strip() or user.display_name
    if data.language is not None:
        user.language = data.language
    db.commit()
    return user


# DELETE /api/users/me: the user deletes their own account and all their data.
@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    """Permanently delete the account and everything linked to it (ORM cascades)."""
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# GET /api/users/me/flags: therapist replies to my high-risk messages (shown on the dashboard).
@router.get("/me/flags", response_model=List[MyFlagOut])
def my_flags(user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    rows = db.execute(
        select(RiskFlag, Message.session_id)
        .join(Message, RiskFlag.message_id == Message.id)
        .join(ChatSession, Message.session_id == ChatSession.id)
        .where(ChatSession.user_id == user.id)
        .order_by(RiskFlag.id.desc())
    ).all()
    return [
        MyFlagOut(
            id=flag.id, session_id=session_id, status=flag.status,
            therapist_reply=flag.therapist_reply, created_at=flag.created_at,
            reviewed_at=flag.reviewed_at,
        )
        for flag, session_id in rows
    ]
