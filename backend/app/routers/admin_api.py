"""Admin statistics (FR-22). Management itself is done in the SQLAdmin panel at /admin."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ChatSession, Comment, FlagStatus, Message, MoodEntry, Post, Report, ReportStatus, RiskFlag,
    Role, User,
)
from app.schemas import AdminStatsOut
from app.security import require_role

router = APIRouter(prefix="/api/admin", tags=["admin"])


# Count rows in a table, optionally with a condition.
def _count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


# GET /api/admin/stats: numbers for the admin home page (admins only).
@router.get("/stats", response_model=AdminStatsOut)
def stats(_: User = Depends(require_role(Role.ADMIN)), db: Session = Depends(get_db)):
    by_role = {r.value: 0 for r in Role}
    by_role.update({role.value: n for role, n in db.execute(
        select(User.role, func.count()).group_by(User.role)
    ).all()})
    return AdminStatsOut(
        users_by_role=by_role,
        active_users=_count(db, User, User.is_active.is_(True)),
        chat_sessions=_count(db, ChatSession),
        messages=_count(db, Message),
        open_flags=_count(db, RiskFlag, RiskFlag.status == FlagStatus.OPEN),
        pending_reports=_count(db, Report, Report.status == ReportStatus.PENDING),
        posts=_count(db, Post),
        comments=_count(db, Comment),
        mood_entries=_count(db, MoodEntry),
    )
