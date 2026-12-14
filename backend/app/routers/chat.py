"""Chat endpoints (FR-04..FR-08). The core flow of Uns: report sequence diagram 3.4."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.crisis_keywords import keyword_risk_check
from app.ai.prompts import CRISIS_NOTICE
from app.ai.service import Analyzer, AnalysisResult, LLMError, fallback_reply, get_ai_service
from app.config import settings
from app.database import get_db
from app.models import (
    ChatSession, Emotion, FlagSource, Message, RiskFlag, RiskLevel, Role, Sender, User,
)
from app.ratelimit import limiter
from app.recommender import recommend
from app.schemas import (
    ChatReplyOut, CrisisNoticeOut, MessageIn, MessageOut, RecommendedExerciseOut,
    SessionCreateIn, SessionOut,
)
from app.security import require_role

router = APIRouter(prefix="/api/sessions", tags=["chat"])
current_user = require_role(Role.USER)

CONTEXT_MESSAGES = 10


def _own_session(db: Session, session_id: int, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")  # 404 hides others' sessions
    return session


@router.get("", response_model=List[SessionOut])
def list_sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.id.desc())
    ).all()


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    data: SessionCreateIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    session = ChatSession(user_id=user.id, title=data.title.strip())
    db.add(session)
    db.commit()
    return session


@router.get("/{session_id}/messages", response_model=List[MessageOut])
def list_messages(session_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own_session(db, session_id, user).messages


@router.post("/{session_id}/messages", response_model=ChatReplyOut, status_code=status.HTTP_201_CREATED)
def send_message(
    session_id: int,
    data: MessageIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    ai: Analyzer = Depends(get_ai_service),
):
    limiter.hit(f"chat:{user.id}", settings.chat_messages_per_minute, 60)
    session = _own_session(db, session_id, user)
    language = user.language.value

    # Context = previous messages of this session (before saving the new one).
    previous = db.scalars(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.id.desc())
        .limit(CONTEXT_MESSAGES)
    ).all()
    history = [
        ("user" if m.sender == Sender.USER else "assistant", m.content) for m in reversed(previous)
    ]

    user_msg = Message(session_id=session.id, sender=Sender.USER, content=data.content)
    db.add(user_msg)
    if not session.title:
        session.title = data.content[:50]

    keyword_hit = keyword_risk_check(data.content)
    try:
        result = ai.analyze(data.content, history, language)
    except LLMError:
        result = AnalysisResult(
            emotion=Emotion.NEUTRAL,
            risk_level=RiskLevel.HIGH if keyword_hit else RiskLevel.NONE,
            reply=fallback_reply(language),
        )
    if keyword_hit:
        result.risk_level = RiskLevel.HIGH          # keywords always win

    user_msg.emotion = result.emotion
    user_msg.risk_level = result.risk_level
    bot_msg = Message(session_id=session.id, sender=Sender.BOT, content=result.reply)
    db.add(bot_msg)
    db.flush()

    crisis = None
    if result.risk_level == RiskLevel.HIGH:
        db.add(RiskFlag(
            message_id=user_msg.id,
            source=FlagSource.KEYWORD if keyword_hit else FlagSource.LLM,
        ))
        hotlines = [h.strip() for h in settings.crisis_hotlines.split(",") if h.strip()]
        crisis = CrisisNoticeOut(message=CRISIS_NOTICE[language], hotlines=hotlines)

    recommended = recommend(db, user, result.emotion, message=user_msg)
    db.commit()

    return ChatReplyOut(
        user_message=MessageOut.model_validate(user_msg),
        bot_message=MessageOut.model_validate(bot_msg),
        exercises=[
            RecommendedExerciseOut(
                user_exercise_id=ue.id,
                exercise_id=ue.exercise.id,
                title=ue.exercise.title_ar if language == "ar" else ue.exercise.title_en,
                approach=ue.exercise.approach,
                duration_min=ue.exercise.duration_min,
            )
            for ue in recommended
        ],
        crisis_notice=crisis,
    )
