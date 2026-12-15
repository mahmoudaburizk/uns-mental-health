"""SQLAdmin panel at /admin (FR-19..FR-21). Admin accounts only.

- Users: create therapists, change roles, deactivate or delete accounts.
- Exercises: manage bilingual content and its emotion mapping.
- Moderation: reports with "hide content" / "dismiss" actions; posts and comments can be hidden.
Chat messages are intentionally NOT exposed here (privacy): only therapists see flagged sessions.
"""
from datetime import datetime, timezone
from typing import List

from fastapi import FastAPI
from sqladmin import Admin, ModelView, action
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse

from app.accounts import generate_alias, get_user_by_email, normalize_email
from app.config import settings
from app.database import SessionLocal, engine as default_engine
from app.models import (
    Comment, Exercise, Post, Report, ReportStatus, RiskFlag, Role, User,
)
from app.security import hash_password, verify_password

BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")

# Session factory used by the admin hooks/actions; mount_admin() can swap it (tests).
_session_factory = SessionLocal


def _db():
    return _session_factory()


# Login for the admin panel: only active accounts with the admin role get in.
class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        email, password = str(form.get("username", "")), str(form.get("password", ""))
        with _db() as db:
            user = get_user_by_email(db, email)
            ok = (
                user is not None and user.is_active and user.role == Role.ADMIN
                and verify_password(password, user.password_hash)
            )
            if ok:
                request.session.update({"admin_user_id": user.id})
        return ok

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        user_id = request.session.get("admin_user_id")
        if not user_id:
            return False
        with _db() as db:
            user = db.get(User, user_id)
            return bool(user and user.is_active and user.role == Role.ADMIN)


# IDs of the rows the admin selected in the list.
def _pks(request: Request) -> List[int]:
    return [int(pk) for pk in request.query_params.get("pks", "").split(",") if pk.strip()]


# Go back to the page the admin came from.
def _back(request: Request) -> RedirectResponse:
    return RedirectResponse(request.headers.get("referer") or "/admin", status_code=302)


# Users page: manage accounts and roles.
class UserAdmin(ModelView, model=User):
    name_plural = "Users"
    icon = "fa-solid fa-user"
    column_list = [User.id, User.email, User.display_name, User.anon_alias, User.role,
                   User.language, User.is_active, User.created_at]
    column_details_exclude_list = [User.password_hash, User.sessions, User.mood_entries,
                                   User.user_exercises, User.posts, User.comments, User.reports]
    column_searchable_list = [User.email, User.display_name, User.anon_alias]
    column_sortable_list = [User.id, User.created_at, User.role]
    form_columns = [User.email, User.password_hash, User.display_name, User.role,
                    User.language, User.is_active]
    form_args = {"password_hash": {"label": "Password (type a new one to change it)"}}

    # Before saving a user: hash a newly typed password and give new users an alias.
    async def on_model_change(self, data: dict, model: User, is_created: bool, request: Request) -> None:
        if data.get("email"):
            data["email"] = normalize_email(data["email"])
        password = data.get("password_hash") or ""
        if password and not password.startswith(BCRYPT_PREFIXES):
            if not 8 <= len(password.encode("utf-8")) <= 72:
                raise ValueError("Password must be 8-72 characters")
            data["password_hash"] = hash_password(password)
        elif not password:
            if is_created:
                raise ValueError("Password is required")
            data.pop("password_hash", None)            # keep the existing hash
        if is_created:
            with _db() as db:
                model.anon_alias = generate_alias(db)


# Exercises page: add or edit exercises in both languages.
class ExerciseAdmin(ModelView, model=Exercise):
    name_plural = "Exercises"
    icon = "fa-solid fa-person-walking"
    column_list = [Exercise.id, Exercise.title_en, Exercise.title_ar, Exercise.approach,
                   Exercise.target_emotion, Exercise.duration_min, Exercise.is_active]
    column_searchable_list = [Exercise.title_en, Exercise.title_ar]
    column_sortable_list = [Exercise.id, Exercise.target_emotion]


# Reports page: the admin hides harmful content or dismisses the report.
class ReportAdmin(ModelView, model=Report):
    name_plural = "Reports"
    icon = "fa-solid fa-flag"
    can_create = False
    column_list = [Report.id, Report.status, Report.reason, Report.post_id, Report.comment_id,
                   Report.created_at]
    column_sortable_list = [Report.id, Report.status, Report.created_at]
    column_default_sort = [(Report.id, True)]
    form_columns = [Report.status]

    @action(name="hide_content", label="Hide reported content",
            confirmation_message="Hide the reported post/comment and resolve these reports?")
    async def hide_content(self, request: Request):
        with _db() as db:
            for pk in _pks(request):
                report = db.get(Report, pk)
                if report is None:
                    continue
                target = report.post or report.comment
                if target is not None:
                    target.is_hidden = True
                report.status = ReportStatus.RESOLVED
            db.commit()
        return _back(request)

    @action(name="dismiss", label="Dismiss (keep content)",
            confirmation_message="Mark these reports as resolved without hiding anything?")
    async def dismiss(self, request: Request):
        with _db() as db:
            for pk in _pks(request):
                report = db.get(Report, pk)
                if report is not None:
                    report.status = ReportStatus.RESOLVED
            db.commit()
        return _back(request)


# Posts and comments pages: the author is not shown, the admin can only hide.
class PostAdmin(ModelView, model=Post):
    name_plural = "Posts"
    icon = "fa-solid fa-comments"
    can_create = False
    column_list = [Post.id, Post.content, Post.is_hidden, Post.created_at]
    column_details_exclude_list = [Post.user, Post.user_id]
    column_searchable_list = [Post.content]
    column_default_sort = [(Post.id, True)]
    form_columns = [Post.is_hidden]


class CommentAdmin(ModelView, model=Comment):
    name_plural = "Comments"
    icon = "fa-solid fa-comment"
    can_create = False
    column_list = [Comment.id, Comment.post_id, Comment.content, Comment.is_hidden, Comment.created_at]
    column_details_exclude_list = [Comment.user, Comment.user_id]
    column_searchable_list = [Comment.content]
    column_default_sort = [(Comment.id, True)]
    form_columns = [Comment.is_hidden]


class RiskFlagAdmin(ModelView, model=RiskFlag):
    """Read-only overview for the admin; review itself happens in the therapist UI."""
    name_plural = "Risk flags"
    icon = "fa-solid fa-triangle-exclamation"
    can_create = can_edit = can_delete = False
    column_list = [RiskFlag.id, RiskFlag.status, RiskFlag.source, RiskFlag.therapist_id,
                   RiskFlag.created_at, RiskFlag.reviewed_at]
    column_details_exclude_list = [RiskFlag.message, RiskFlag.therapist_reply]
    column_default_sort = [(RiskFlag.id, True)]


# Add the admin panel to the app with all its pages.
def mount_admin(app: FastAPI, engine=None, session_maker=None) -> Admin:
    global _session_factory
    if session_maker is not None:
        _session_factory = session_maker
    admin = Admin(
        app,
        engine=engine or default_engine,
        session_maker=session_maker,
        title="Uns Admin",
        authentication_backend=AdminAuth(secret_key=settings.jwt_secret + ":admin-session"),
    )
    for view in (UserAdmin, ExerciseAdmin, ReportAdmin, PostAdmin, CommentAdmin, RiskFlagAdmin):
        admin.add_view(view)
    return admin
