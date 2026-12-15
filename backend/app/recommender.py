"""Rule-based exercise recommendation (report 4.1.6). No ML."""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Emotion, Exercise, Message, User, UserExercise


def recommend(
    db: Session, user: User, emotion: Emotion, message: Optional[Message] = None, limit: int = 3
) -> List[UserExercise]:
    """Pick up to `limit` active exercises for `emotion`, skipping ones this user got in
    the last 24 h, alternating CBT/DBT. Saves them as `recommended` user_exercises."""
    # Exercises this user already got in the last 24 hours (to avoid repeats).
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    recent_ids = set(
        db.scalars(
            select(UserExercise.exercise_id).where(
                UserExercise.user_id == user.id, UserExercise.recommended_at >= since
            )
        )
    )
    # Active exercises for this emotion that were not given recently.
    candidates = [
        ex
        for ex in db.scalars(
            select(Exercise)
            .where(Exercise.is_active.is_(True), Exercise.target_emotion == emotion)
            .order_by(Exercise.id)
        )
        if ex.id not in recent_ids
    ]
    # Interleave approaches so the user sees both CBT and DBT when possible.
    by_approach = {}
    for ex in candidates:
        by_approach.setdefault(ex.approach, []).append(ex)
    picked: List[Exercise] = []
    while len(picked) < limit and any(by_approach.values()):
        for group in by_approach.values():
            if group and len(picked) < limit:
                picked.append(group.pop(0))

    # Save each pick as a 'recommended' exercise for this user.
    created = []
    for ex in picked:
        ue = UserExercise(user_id=user.id, exercise_id=ex.id, message=message, exercise=ex)
        db.add(ue)
        created.append(ue)
    db.flush()
    return created
