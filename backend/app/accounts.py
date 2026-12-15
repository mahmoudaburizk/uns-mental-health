"""Account helpers shared by the auth router and the seed script."""
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Language, Role, User
from app.security import hash_password


def generate_alias(db: Session) -> str:
    """Return a unique public pseudonym such as 'Anonymous-48213'."""
    while True:
        alias = f"Anonymous-{secrets.randbelow(90000) + 10000}"
        if db.scalar(select(User.id).where(User.anon_alias == alias)) is None:
            return alias


# Emails are compared in lowercase without spaces.
def normalize_email(email: str) -> str:
    return email.strip().lower()


# Create an account with a hashed password and a random anonymous alias.
def create_user(
    db: Session,
    email: str,
    password: str,
    display_name: str,
    language: Language = Language.AR,
    role: Role = Role.USER,
) -> User:
    user = User(
        email=normalize_email(email),
        password_hash=hash_password(password),
        display_name=display_name,
        anon_alias=generate_alias(db),
        role=role,
        language=language,
    )
    db.add(user)
    db.flush()
    return user


# Find a user by email (or None).
def get_user_by_email(db: Session, email: str):
    return db.scalar(select(User).where(User.email == normalize_email(email)))
