"""Seed the database: bilingual exercises + the first admin account.

Run from the backend folder after migrations:
    python -m seed.seed
Safe to run more than once (exercises are matched by title_en; admin by email).
"""
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts import create_user, get_user_by_email
from app.config import settings
from app.database import SessionLocal
from app.models import Approach, Emotion, Exercise, Language, Role

EXERCISES_FILE = Path(__file__).with_name("exercises.json")


def seed_exercises(db: Session) -> int:
    """Insert or update exercises from exercises.json. Returns how many were added."""
    data = json.loads(EXERCISES_FILE.read_text(encoding="utf-8"))
    added = 0
    for item in data:
        fields = dict(
            title_ar=item["title_ar"],
            steps_en=item["steps_en"],
            steps_ar=item["steps_ar"],
            approach=Approach(item["approach"]),
            target_emotion=Emotion(item["target_emotion"]),
            duration_min=int(item["duration_min"]),
        )
        ex = db.scalar(select(Exercise).where(Exercise.title_en == item["title_en"]))
        if ex is None:
            db.add(Exercise(title_en=item["title_en"], **fields))
            added += 1
        else:
            for key, value in fields.items():
                setattr(ex, key, value)
    return added


def seed_admin(db: Session) -> str:
    if not settings.admin_email or not settings.admin_password:
        return "skipped (set ADMIN_EMAIL and ADMIN_PASSWORD in .env)"
    if get_user_by_email(db, settings.admin_email):
        return "already exists"
    create_user(
        db,
        settings.admin_email,
        settings.admin_password,
        display_name="Admin",
        language=Language.EN,
        role=Role.ADMIN,
    )
    return "created"


def seed_therapist(db: Session) -> str:
    if not settings.therapist_email or not settings.therapist_password:
        return "skipped (set THERAPIST_EMAIL and THERAPIST_PASSWORD)"
    if get_user_by_email(db, settings.therapist_email):
        return "already exists"
    create_user(
        db,
        settings.therapist_email,
        settings.therapist_password,
        display_name="Therapist",
        language=Language.AR,
        role=Role.THERAPIST,
    )
    return "created"


def main() -> None:
    with SessionLocal() as db:
        added = seed_exercises(db)
        admin = seed_admin(db)
        therapist = seed_therapist(db)
        db.commit()
        total = db.query(Exercise).count()
    print(f"Exercises: {added} added, {total} total")
    print(f"Admin account: {admin}")
    print(f"Therapist account: {therapist}")


if __name__ == "__main__":
    main()
