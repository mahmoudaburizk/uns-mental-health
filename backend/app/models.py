"""SQLAlchemy models: the 10 tables from the ERD (report section 3.4.3).

Written with typing.Optional/List so it runs on Python 3.9+.
"""
import enum
from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.database import Base


# Current time in UTC, used as the default for every created_at column.
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every database.

    SQLite drops the timezone, so values are stored as UTC and read back with tzinfo=UTC.
    PostgreSQL returns them in the server's session timezone (e.g. +02:00), so they are
    converted back to UTC. Either way the API always returns ISO times ending in Z.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            value = value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            value = value.astimezone(timezone.utc)
        return value


# ---------- Enumerations ----------

# The three account types.
class Role(str, enum.Enum):
    USER = "user"
    THERAPIST = "therapist"
    ADMIN = "admin"


# Interface and reply language.
class Language(str, enum.Enum):
    AR = "ar"
    EN = "en"


# Who wrote a chat message.
class Sender(str, enum.Enum):
    USER = "user"
    BOT = "bot"


# The six emotions the AI can detect in a message.
class Emotion(str, enum.Enum):
    SADNESS = "sadness"
    ANXIETY = "anxiety"
    ANGER = "anger"
    STRESS = "stress"
    JOY = "joy"
    NEUTRAL = "neutral"


# Risk level of a message; HIGH opens a case for a therapist.
class RiskLevel(str, enum.Enum):
    NONE = "none"
    LOW = "low"
    HIGH = "high"


# What raised a risk flag: the AI or the keyword check.
class FlagSource(str, enum.Enum):
    LLM = "llm"
    KEYWORD = "keyword"


# Life cycle of a therapist case.
class FlagStatus(str, enum.Enum):
    OPEN = "open"
    REVIEWED = "reviewed"
    CLOSED = "closed"


# Therapy approach of an exercise.
class Approach(str, enum.Enum):
    CBT = "CBT"
    DBT = "DBT"


# Whether a recommended exercise was done.
class ExerciseStatus(str, enum.Enum):
    RECOMMENDED = "recommended"
    COMPLETED = "completed"


# Status of a community report for the admin.
class ReportStatus(str, enum.Enum):
    PENDING = "pending"
    RESOLVED = "resolved"


def str_enum(enum_cls):
    """Store enums as plain VARCHAR values (portable across SQLite and PostgreSQL)."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
        length=20,
    )


# ---------- Tables ----------

# An account (user, therapist or admin).
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    anon_alias: Mapped[str] = mapped_column(String(40), unique=True)   # e.g. Anonymous-48213
    role: Mapped[Role] = mapped_column(str_enum(Role), default=Role.USER)
    language: Mapped[Language] = mapped_column(str_enum(Language), default=Language.AR)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    # cascade="all, delete-orphan": deleting a user deletes all their data too.
    sessions: Mapped[List["ChatSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    mood_entries: Mapped[List["MoodEntry"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    user_exercises: Mapped[List["UserExercise"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    posts: Mapped[List["Post"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    comments: Mapped[List["Comment"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    reports: Mapped[List["Report"]] = relationship(
        back_populates="reporter", cascade="all, delete-orphan"
    )
    reviewed_flags: Mapped[List["RiskFlag"]] = relationship(back_populates="therapist")

    def __str__(self) -> str:  # shown in admin panel
        return f"{self.display_name} <{self.email}>"


# One conversation with the AI.
class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="sessions")
    messages: Mapped[List["Message"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Message.id"
    )


# One chat message, from the user or the bot. User messages store emotion and risk.
class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    sender: Mapped[Sender] = mapped_column(str_enum(Sender))
    content: Mapped[str] = mapped_column(Text)
    emotion: Mapped[Optional[Emotion]] = mapped_column(str_enum(Emotion), nullable=True)
    risk_level: Mapped[Optional[RiskLevel]] = mapped_column(str_enum(RiskLevel), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    session: Mapped["ChatSession"] = relationship(back_populates="messages")
    risk_flag: Mapped[Optional["RiskFlag"]] = relationship(
        back_populates="message", cascade="all, delete-orphan", uselist=False
    )


# A case for a therapist, opened when a message is high risk.
class RiskFlag(Base):
    __tablename__ = "risk_flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), unique=True    # at most one flag per message
    )
    therapist_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[FlagSource] = mapped_column(str_enum(FlagSource))
    status: Mapped[FlagStatus] = mapped_column(
        str_enum(FlagStatus), default=FlagStatus.OPEN, index=True
    )
    therapist_reply: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)

    message: Mapped["Message"] = relationship(back_populates="risk_flag")
    therapist: Mapped[Optional["User"]] = relationship(back_populates="reviewed_flags")


# A CBT/DBT exercise, with title and steps in both languages.
class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    title_en: Mapped[str] = mapped_column(String(200), unique=True)
    title_ar: Mapped[str] = mapped_column(String(200))
    steps_en: Mapped[str] = mapped_column(Text)
    steps_ar: Mapped[str] = mapped_column(Text)
    approach: Mapped[Approach] = mapped_column(str_enum(Approach))
    target_emotion: Mapped[Emotion] = mapped_column(str_enum(Emotion), index=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=5)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    def __str__(self) -> str:
        return self.title_en


# An exercise recommended to a user (and whether they completed it).
class UserExercise(Base):
    __tablename__ = "user_exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    message_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[ExerciseStatus] = mapped_column(
        str_enum(ExerciseStatus), default=ExerciseStatus.RECOMMENDED
    )
    recommended_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)

    user: Mapped["User"] = relationship(back_populates="user_exercises")
    exercise: Mapped["Exercise"] = relationship()
    message: Mapped[Optional["Message"]] = relationship()


# A daily mood score from 1 to 5.
class MoodEntry(Base):
    __tablename__ = "mood_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "entry_date", name="uq_mood_user_day"),   # one entry per user per day
        CheckConstraint("score BETWEEN 1 AND 5", name="ck_mood_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    score: Mapped[int] = mapped_column(Integer)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entry_date: Mapped[date] = mapped_column(Date)

    user: Mapped["User"] = relationship(back_populates="mood_entries")


# A community post (shown under the user's anonymous alias).
class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    content: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)   # hidden by the admin
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="posts")
    comments: Mapped[List["Comment"]] = relationship(
        back_populates="post", cascade="all, delete-orphan", order_by="Comment.id"
    )
    reports: Mapped[List["Report"]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )


# A comment on a community post.
class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    post: Mapped["Post"] = relationship(back_populates="comments")
    user: Mapped["User"] = relationship(back_populates="comments")
    reports: Mapped[List["Report"]] = relationship(
        back_populates="comment", cascade="all, delete-orphan"
    )


# A report of a harmful post or comment, for the admin to review.
class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "(post_id IS NOT NULL) OR (comment_id IS NOT NULL)", name="ck_report_target"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    post_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=True
    )
    comment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("comments.id", ondelete="CASCADE"), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[ReportStatus] = mapped_column(
        str_enum(ReportStatus), default=ReportStatus.PENDING
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    reporter: Mapped["User"] = relationship(back_populates="reports")
    post: Mapped[Optional["Post"]] = relationship(back_populates="reports")
    comment: Mapped[Optional["Comment"]] = relationship(back_populates="reports")
