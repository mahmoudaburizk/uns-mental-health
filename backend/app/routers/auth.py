"""Authentication endpoints: register, login, current user (FR-01, FR-02)."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.accounts import create_user, get_user_by_email
from app.database import get_db
from app.models import User
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.config import settings
from app.ratelimit import client_ip, limit_by_ip, limiter
from app.security import (
    clear_auth_cookie, create_access_token, get_current_user, set_auth_cookie, verify_password,
)

# All endpoints here start with /api/auth.
router = APIRouter(prefix="/api/auth", tags=["auth"])


def _session(response: Response, user: User) -> TokenOut:
    token = create_access_token(user)
    set_auth_cookie(response, token)
    # The token is also in the body for API clients; the mobile app ignores it and relies on the cookie.
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


# POST /api/auth/register: create an account and log in straight away.
@router.post(
    "/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_by_ip("register", lambda: settings.registrations_per_hour, 3600))],
)
def register(data: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if not data.accepted_terms:
        raise HTTPException(status_code=400, detail="You must accept the terms and disclaimer")
    if get_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email is already registered")
    # Public registration always creates a normal user; therapists are created by the admin.
    user = create_user(db, data.email, data.password, data.display_name, data.language)
    db.commit()
    return _session(response, user)


# POST /api/auth/login: check email and password, return a token.
@router.post(
    "/login",
    response_model=TokenOut,
    dependencies=[Depends(limit_by_ip("login", lambda: settings.login_requests_per_15min, 900))],
)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    # Per account too, so one email cannot be guessed at quickly even from changing addresses.
    limiter.hit(f"login-email:{data.email.strip().lower()}", settings.login_attempts_per_15min * 2, 900)
    limiter.hit(f"login-ip-email:{client_ip(request)}:{data.email.strip().lower()}",
                settings.login_attempts_per_15min, 900)
    user = get_user_by_email(db, data.email)
    # Same message for wrong email or wrong password, so attackers can't guess emails.
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    return _session(response, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    clear_auth_cookie(response)


# GET /api/auth/me: who is logged in (used when the app starts).
@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
