"""Exercises, daily mood and progress (FR-08..FR-11)."""
import re
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    ChatSession, Emotion, Exercise, ExerciseStatus, Message, MoodEntry, Role, Sender, User,
    UserExercise,
)
from app.schemas import (
    ExerciseDetailOut, ExerciseDoneIn, ExerciseSummaryOut, MoodIn, MoodOut, ProgressOut,
    UserExerciseOut,
)
from app.security import get_current_user, require_role

# All endpoints here start with /api.
router = APIRouter(prefix="/api", tags=["wellness"])
current_user = require_role(Role.USER)

# Removes the '1.' or '2)' at the start of each exercise step.
_STEP_NUMBER = re.compile(r"^\s*\d+[.)]\s*")


def today() -> date:
    """'Today' in the app's timezone (Cairo by default), not the server's UTC date."""
    return datetime.now(ZoneInfo(settings.app_timezone)).date()


# ---------- helpers ----------

def _is_ar(user: User) -> bool:
    return user.language.value == "ar"


# Short view of an exercise, with the title in the user's language.
def summary(ex: Exercise, user: User) -> ExerciseSummaryOut:
    return ExerciseSummaryOut(
        id=ex.id,
        title=ex.title_ar if _is_ar(user) else ex.title_en,
        approach=ex.approach,
        target_emotion=ex.target_emotion,
        duration_min=ex.duration_min,
    )


def _user_exercise_out(ue: UserExercise, user: User) -> UserExerciseOut:
    return UserExerciseOut(
        id=ue.id,
        exercise=summary(ue.exercise, user),
        status=ue.status,
        recommended_at=ue.recommended_at,
        completed_at=ue.completed_at,
    )


# Load an exercise or answer 404 if it is missing or turned off by the admin.
def _active_exercise(db: Session, exercise_id: int) -> Exercise:
    ex = db.get(Exercise, exercise_id)
    if ex is None or not ex.is_active:
        raise HTTPException(status_code=404, detail="Exercise not found")
    return ex


# ---------- exercises ----------

# GET /api/exercises: the exercise library, optionally filtered by emotion.
@router.get("/exercises", response_model=List[ExerciseSummaryOut])
def list_exercises(
    emotion: Optional[Emotion] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(Exercise).where(Exercise.is_active.is_(True)).order_by(Exercise.id)
    if emotion is not None:
        q = q.where(Exercise.target_emotion == emotion)
    return [summary(ex, user) for ex in db.scalars(q)]


# GET /api/exercises/{id}: one exercise with its steps as a list.
@router.get("/exercises/{exercise_id}", response_model=ExerciseDetailOut)
def get_exercise(exercise_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ex = _active_exercise(db, exercise_id)
    raw = ex.steps_ar if _is_ar(user) else ex.steps_en
    steps = [_STEP_NUMBER.sub("", line).strip() for line in raw.splitlines() if line.strip()]
    return ExerciseDetailOut(**summary(ex, user).model_dump(), steps=steps)


# GET /api/me/exercises: exercises recommended to me (optionally by status).
@router.get("/me/exercises", response_model=List[UserExerciseOut])
def my_exercises(
    status_filter: Optional[ExerciseStatus] = Query(default=None, alias="status"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = select(UserExercise).where(UserExercise.user_id == user.id).order_by(UserExercise.id.desc())
    if status_filter is not None:
        q = q.where(UserExercise.status == status_filter)
    return [_user_exercise_out(ue, user) for ue in db.scalars(q)]


# POST .../complete: mark a recommended exercise as done.
@router.post("/me/exercises/{user_exercise_id}/complete", response_model=UserExerciseOut)
def complete_exercise(
    user_exercise_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    ue = db.get(UserExercise, user_exercise_id)
    if ue is None or ue.user_id != user.id:
        raise HTTPException(status_code=404, detail="Exercise not found")
    if ue.status != ExerciseStatus.COMPLETED:          # idempotent: keep first completion time
        ue.status = ExerciseStatus.COMPLETED
        ue.completed_at = datetime.now(timezone.utc)
        db.commit()
    return _user_exercise_out(ue, user)


# POST /api/me/exercises: log an exercise done from the library.
@router.post("/me/exercises", response_model=UserExerciseOut, status_code=status.HTTP_201_CREATED)
def log_exercise_done(data: ExerciseDoneIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Record an exercise the user did from the library (not from a chat recommendation)."""
    ex = _active_exercise(db, data.exercise_id)
    now = datetime.now(timezone.utc)
    ue = UserExercise(
        user_id=user.id, exercise=ex, status=ExerciseStatus.COMPLETED,
        recommended_at=now, completed_at=now,
    )
    db.add(ue)
    db.commit()
    return _user_exercise_out(ue, user)


# ---------- mood ----------

# PUT /api/mood/today: save today's mood (updates it if already logged today).
@router.put("/mood/today", response_model=MoodOut)
def set_today_mood(data: MoodIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    day = today()
    entry = db.scalar(
        select(MoodEntry).where(MoodEntry.user_id == user.id, MoodEntry.entry_date == day)
    )
    if entry is None:
        entry = MoodEntry(user_id=user.id, entry_date=day)
        db.add(entry)
    entry.score = data.score
    entry.note = data.note.strip() if data.note and data.note.strip() else None
    db.commit()
    return entry


# GET /api/mood: mood history for the last N days (for the chart).
@router.get("/mood", response_model=List[MoodOut])
def mood_history(
    days: int = Query(default=30, ge=1, le=365),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    start = today() - timedelta(days=days - 1)
    return db.scalars(
        select(MoodEntry)
        .where(MoodEntry.user_id == user.id, MoodEntry.entry_date >= start)
        .order_by(MoodEntry.entry_date)
    ).all()


# ---------- progress ----------

# How many days in a row the user has logged their mood.
def _streak(logged: set, day: date) -> int:
    if day not in logged:            # not logged yet today: streak can still continue from yesterday
        day -= timedelta(days=1)
    n = 0
    while day in logged:
        n += 1
        day -= timedelta(days=1)
    return n


# GET /api/progress: numbers for the progress page.
@router.get("/progress", response_model=ProgressOut)
def progress(
    days: int = Query(default=30, ge=1, le=365),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    day = today()
    start_day = day - timedelta(days=days - 1)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # Mood entries in the period, and all days ever logged (for the streak).
    moods = db.scalars(
        select(MoodEntry).where(MoodEntry.user_id == user.id, MoodEntry.entry_date >= start_day)
    ).all()
    all_mood_days = set(db.scalars(select(MoodEntry.entry_date).where(MoodEntry.user_id == user.id)))

    # How many of my messages had each emotion in the period.
    emotion_rows = db.execute(
        select(Message.emotion, func.count())
        .join(ChatSession, Message.session_id == ChatSession.id)
        .where(
            ChatSession.user_id == user.id,
            Message.sender == Sender.USER,
            Message.emotion.is_not(None),
            Message.created_at >= since,
        )
        .group_by(Message.emotion)
    ).all()
    emotion_counts = {e.value: 0 for e in Emotion}
    emotion_counts.update({emotion.value: count for emotion, count in emotion_rows})

    # Exercises recommended in the period and how many were completed.
    exercises = db.scalars(
        select(UserExercise).where(UserExercise.user_id == user.id, UserExercise.recommended_at >= since)
    ).all()
    completed = sum(1 for ue in exercises if ue.status == ExerciseStatus.COMPLETED)

    return ProgressOut(
        days=days,
        mood_entries=len(moods),
        mood_average=round(sum(m.score for m in moods) / len(moods), 2) if moods else None,
        mood_streak_days=_streak(all_mood_days, day),
        emotion_counts=emotion_counts,
        exercises_recommended=len(exercises),
        exercises_completed=completed,
        completion_rate=round(completed / len(exercises), 2) if exercises else None,
    )
