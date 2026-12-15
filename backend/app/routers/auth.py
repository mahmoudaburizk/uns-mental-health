"""Authentication endpoints: register, login, current user (FR-01, FR-02)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.accounts import create_user, get_user_by_email
from app.database import get_db
from app.models import User
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import create_access_token, get_current_user, verify_password

# All endpoints here start with /api/auth.
router = APIRouter(prefix="/api/auth", tags=["auth"])


# POST /api/auth/register: create an account and log in straight away.
@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if not data.accepted_terms:
        raise HTTPException(status_code=400, detail="You must accept the terms and disclaimer")
    if get_user_by_email(db, data.email):
        raise HTTPException(status_code=400, detail="Email is already registered")
    # Public registration always creates a normal user; therapists are created by the admin.
    user = create_user(db, data.email, data.password, data.display_name, data.language)
    db.commit()
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


# POST /api/auth/login: check email and password, return a token.
@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = get_user_by_email(db, data.email)
    # Same message for wrong email or wrong password, so attackers can't guess emails.
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


# GET /api/auth/me: who is logged in (used when the page reloads).
@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
