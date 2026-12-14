"""Pydantic request/response models."""
from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models import (
    Approach, Emotion, ExerciseStatus, FlagSource, FlagStatus, Language, ReportStatus, RiskLevel,
    Role, Sender,
)


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt uses max 72 bytes
    display_name: str = Field(min_length=1, max_length=100)
    language: Language = Language.AR
    accepted_terms: bool

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("display_name must not be empty")
        return v

    @field_validator("password")
    @classmethod
    def password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("password is too long")
        # At least one letter and one digit: rejects the most common weak choices (12345678, password).
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("password needs at least one letter and one number")
        return v


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)  # no strict check: login only looks the account up
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    anon_alias: str
    role: Role
    language: Language
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Chat (Sprint 2) ----------

class SessionCreateIn(BaseModel):
    title: str = Field(default="", max_length=200)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    started_at: datetime


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message must not be empty")
        return v


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: Sender
    content: str
    emotion: Optional[Emotion] = None
    risk_level: Optional[RiskLevel] = None
    created_at: datetime


class RecommendedExerciseOut(BaseModel):
    user_exercise_id: int
    exercise_id: int
    title: str
    approach: Approach
    duration_min: int


class CrisisNoticeOut(BaseModel):
    message: str
    hotlines: List[str]


class ChatReplyOut(BaseModel):
    user_message: MessageOut
    bot_message: MessageOut
    exercises: List[RecommendedExerciseOut]
    crisis_notice: Optional[CrisisNoticeOut] = None


# ---------- Wellness: exercises, mood, progress (Sprint 3) ----------

class ExerciseSummaryOut(BaseModel):
    id: int
    title: str
    approach: Approach
    target_emotion: Emotion
    duration_min: int


class ExerciseDetailOut(ExerciseSummaryOut):
    steps: List[str]


class UserExerciseOut(BaseModel):
    id: int
    exercise: ExerciseSummaryOut
    status: ExerciseStatus
    recommended_at: datetime
    completed_at: Optional[datetime] = None


class ExerciseDoneIn(BaseModel):
    exercise_id: int


class MoodIn(BaseModel):
    score: int = Field(ge=1, le=5)
    note: Optional[str] = Field(default=None, max_length=1000)


class MoodOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_date: date
    score: int
    note: Optional[str] = None


class ProgressOut(BaseModel):
    days: int
    mood_entries: int
    mood_average: Optional[float] = None
    mood_streak_days: int
    emotion_counts: Dict[str, int]
    exercises_recommended: int
    exercises_completed: int
    completion_rate: Optional[float] = None


# ---------- Account (Sprint 4) ----------

class ProfileUpdateIn(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    language: Optional[Language] = None


class MyFlagOut(BaseModel):
    id: int
    session_id: int
    status: FlagStatus
    therapist_reply: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


# ---------- Community (Sprint 4) ----------

class PostIn(BaseModel):
    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("content must not be empty")
        return v


class CommentIn(PostIn):
    content: str = Field(min_length=1, max_length=2000)


class CommentOut(BaseModel):
    id: int
    author: str            # anon_alias only - never the real identity
    content: str
    created_at: datetime
    is_mine: bool


class PostOut(BaseModel):
    id: int
    author: str
    content: str
    created_at: datetime
    comment_count: int
    is_mine: bool


class PostDetailOut(PostOut):
    comments: List[CommentOut]


class ReportIn(BaseModel):
    post_id: Optional[int] = None
    comment_id: Optional[int] = None
    reason: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.post_id is None) == (self.comment_id is None):
            raise ValueError("give exactly one of post_id or comment_id")
        return self


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ReportStatus


# ---------- Therapist (Sprint 4) ----------

class FlagSummaryOut(BaseModel):
    id: int
    status: FlagStatus
    source: FlagSource
    session_id: int
    user_alias: str
    user_language: Language
    trigger_excerpt: str
    therapist_id: Optional[int] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


class FlagQueueOut(BaseModel):
    """Polled by the therapist screens: drives the badge, page title and browser notification."""
    open_count: int
    overdue_count: int
    oldest_open_at: Optional[datetime] = None
    newest_open_id: Optional[int] = None
    target_minutes: int


class FlagDetailOut(FlagSummaryOut):
    trigger_message_id: int
    therapist_reply: Optional[str] = None
    messages: List[MessageOut]


class FlagUpdateIn(BaseModel):
    status: FlagStatus
    reply: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("status")
    @classmethod
    def not_open(cls, v: FlagStatus) -> FlagStatus:
        if v == FlagStatus.OPEN:
            raise ValueError("status must be reviewed or closed")
        return v


# ---------- Admin (Sprint 4) ----------

class AdminStatsOut(BaseModel):
    users_by_role: Dict[str, int]
    active_users: int
    chat_sessions: int
    messages: int
    open_flags: int
    pending_reports: int
    posts: int
    comments: int
    mood_entries: int
