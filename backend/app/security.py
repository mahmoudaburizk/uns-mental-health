"""Password hashing, JWT tokens and role-based access dependencies."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Role, User

# Reads the token from the 'Authorization: Bearer <token>' header.
bearer_scheme = HTTPBearer(auto_error=False)


# Store passwords only as bcrypt hashes, never as plain text.
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# Check a login password against the stored hash.
def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


# Create a signed JWT login token with the user id, role and expiry time.
def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role.value,
        "iat": now,
        "exp": now + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def set_auth_cookie(response: Response, token: str) -> None:
    """Give the browser the token as an httpOnly cookie, so page scripts (and XSS) cannot read it.

    SameSite=Strict: the browser never sends it with a request started by another site (CSRF).
    """
    response.set_cookie(
        settings.auth_cookie_name,
        token,
        max_age=settings.jwt_expire_hours * 3600,
        httponly=True,
        secure=settings.environment == "production",   # HTTPS only on the real deploy
        samesite="strict",
        path="/api",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(settings.auth_cookie_name, path="/api")


# Dependency: find the logged-in user from the token, or answer 401.
def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Token from the Authorization header (API clients, tests) or the httpOnly cookie (browser)."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = creds.credentials if creds is not None else request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise unauthorized
    try:
        # Check the signature and expiry, then read the user id.
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")
    return user


def require_role(*roles: Role):
    """Dependency factory: allow only users whose role is in `roles`."""

    # Answer 403 if the logged-in user's role is not allowed.
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return user

    return checker
