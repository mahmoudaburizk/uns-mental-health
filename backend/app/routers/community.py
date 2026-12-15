"""Anonymous community (FR-12, FR-13).

Privacy rule: responses expose only the author's anon_alias and an is_mine flag,
never user_id, email or display name. Hidden content is invisible to users.
"""
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Comment, Post, Report, Role, User
from app.schemas import (
    CommentIn, CommentOut, PostDetailOut, PostIn, PostOut, ReportIn, ReportOut,
)
from app.security import require_role

# All endpoints here start with /api; only normal users use the community.
router = APIRouter(prefix="/api", tags=["community"])
current_user = require_role(Role.USER)

# Posts per page.
PAGE_SIZE = 20


# Load a post or answer 404 if it is missing or hidden by the admin.
def _visible_post(db: Session, post_id: int) -> Post:
    post = db.get(Post, post_id)
    if post is None or post.is_hidden:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


# Number of visible comments for each post, in one query.
def _comment_counts(db: Session, post_ids: List[int]) -> Dict[int, int]:
    if not post_ids:
        return {}
    rows = db.execute(
        select(Comment.post_id, func.count())
        .where(Comment.post_id.in_(post_ids), Comment.is_hidden.is_(False))
        .group_by(Comment.post_id)
    ).all()
    return dict(rows)


# Public view of a post: alias only, plus is_mine so the frontend can mark my own posts.
def _post_out(post: Post, user: User, comment_count: int) -> PostOut:
    return PostOut(
        id=post.id, author=post.user.anon_alias, content=post.content,
        created_at=post.created_at, comment_count=comment_count, is_mine=post.user_id == user.id,
    )


def _comment_out(c: Comment, user: User) -> CommentOut:
    return CommentOut(
        id=c.id, author=c.user.anon_alias, content=c.content,
        created_at=c.created_at, is_mine=c.user_id == user.id,
    )


# GET /api/posts: newest visible posts, one page at a time.
@router.get("/posts", response_model=List[PostOut])
def list_posts(
    page: int = Query(default=1, ge=1),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    posts = db.scalars(
        select(Post)
        .where(Post.is_hidden.is_(False))
        .order_by(Post.id.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
    ).all()
    counts = _comment_counts(db, [p.id for p in posts])
    return [_post_out(p, user, counts.get(p.id, 0)) for p in posts]


# POST /api/posts: write a new post.
@router.post("/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(data: PostIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    post = Post(user=user, content=data.content)
    db.add(post)
    db.commit()
    return _post_out(post, user, 0)


# GET /api/posts/{id}: one post with its visible comments.
@router.get("/posts/{post_id}", response_model=PostDetailOut)
def get_post(post_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    post = _visible_post(db, post_id)
    comments = [c for c in post.comments if not c.is_hidden]
    return PostDetailOut(
        **_post_out(post, user, len(comments)).model_dump(),
        comments=[_comment_out(c, user) for c in comments],
    )


# POST /api/posts/{id}/comments: add a comment.
@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    post_id: int, data: CommentIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    post = _visible_post(db, post_id)
    comment = Comment(post=post, user=user, content=data.content)
    db.add(comment)
    db.commit()
    return _comment_out(comment, user)


# POST /api/reports: report a harmful post or comment to the admin.
@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def report_content(data: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.post_id is not None:
        _visible_post(db, data.post_id)
    else:
        comment = db.get(Comment, data.comment_id)
        if comment is None or comment.is_hidden or comment.post.is_hidden:
            raise HTTPException(status_code=404, detail="Comment not found")
    report = Report(
        reporter_id=user.id, post_id=data.post_id, comment_id=data.comment_id,
        reason=data.reason.strip(),
    )
    db.add(report)
    db.commit()
    return report
