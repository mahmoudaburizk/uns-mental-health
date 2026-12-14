"""Model constraints, account-deletion cascade (TC-15 groundwork) and seed data."""
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.accounts import create_user
from app.models import (
    ChatSession, Comment, Emotion, Exercise, Message, MoodEntry, Post, Report,
    RiskFlag, FlagSource, Sender, UserExercise, User,
)
from seed.seed import seed_exercises


def make_user(db, email="u@example.com"):
    return create_user(db, email, "Passw0rd!x", "U")


def test_seed_loads_18_bilingual_exercises(db_session):
    assert seed_exercises(db_session) == 18
    db_session.commit()
    assert seed_exercises(db_session) == 0  # idempotent
    exercises = db_session.query(Exercise).all()
    assert len(exercises) == 18
    for emotion in Emotion:
        assert sum(1 for e in exercises if e.target_emotion == emotion) == 3
    assert all(e.title_ar and e.steps_ar and e.steps_en for e in exercises)


def test_mood_one_entry_per_day(db_session):
    user = make_user(db_session)
    db_session.add(MoodEntry(user_id=user.id, score=3, entry_date=date(2026, 12, 4)))
    db_session.commit()
    db_session.add(MoodEntry(user_id=user.id, score=4, entry_date=date(2026, 12, 4)))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_mood_score_range(db_session):
    user = make_user(db_session)
    db_session.add(MoodEntry(user_id=user.id, score=9, entry_date=date(2026, 12, 4)))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_deleting_user_removes_all_their_data(db_session):
    seed_exercises(db_session)
    user = make_user(db_session)
    other = make_user(db_session, "other@example.com")
    session = ChatSession(user_id=user.id, title="t")
    db_session.add(session)
    db_session.flush()
    msg = Message(session_id=session.id, sender=Sender.USER, content="hi", emotion=Emotion.SADNESS)
    db_session.add(msg)
    db_session.flush()
    db_session.add(RiskFlag(message_id=msg.id, source=FlagSource.KEYWORD))
    ex = db_session.query(Exercise).first()
    db_session.add(UserExercise(user_id=user.id, exercise_id=ex.id, message_id=msg.id))
    db_session.add(MoodEntry(user_id=user.id, score=2, entry_date=date(2026, 12, 4)))
    post = Post(user_id=other.id, content="other's post")
    db_session.add(post)
    db_session.flush()
    db_session.add(Comment(post_id=post.id, user_id=user.id, content="my comment"))
    db_session.add(Report(reporter_id=user.id, post_id=post.id, reason="test"))
    db_session.commit()

    db_session.delete(user)
    db_session.commit()

    for model in (ChatSession, Message, RiskFlag, UserExercise, MoodEntry, Comment, Report):
        assert db_session.query(model).count() == 0, model.__name__
    assert db_session.query(Post).count() == 1          # other user's post stays
    assert db_session.query(Exercise).count() == 18     # shared content stays
    assert db_session.query(User).count() == 1
