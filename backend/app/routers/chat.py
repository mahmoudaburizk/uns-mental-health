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

# All endpoints here start with /api/sessions.
router = APIRouter(prefix="/api/sessions", tags=["chat"])
# Only normal users can chat (not therapists or admins).
current_user = require_role(Role.USER)

# How many earlier messages the AI sees as context.
CONTEXT_MESSAGES = 10


# Load a chat session and make sure it belongs to this user.
def _own_session(db: Session, session_id: int, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")  # 404 hides others' sessions
    return session


# GET /api/sessions: list my chat sessions, newest first.
@router.get("", response_model=List[SessionOut])
def list_sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.id.desc())
    ).all()


# POST /api/sessions: start a new chat session.
@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    data: SessionCreateIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    session = ChatSession(user_id=user.id, title=data.title.strip())
    db.add(session)
    db.commit()
    return session


# GET /api/sessions/{id}/messages: all messages of one of my sessions.
@router.get("/{session_id}/messages", response_model=List[MessageOut])
def list_messages(session_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own_session(db, session_id, user).messages


# POST /api/sessions/{id}/messages: the core flow. The user sends a message and gets
# the AI reply, the detected emotion, exercises and, if needed, a crisis notice.
@router.post("/{session_id}/messages", response_model=ChatReplyOut, status_code=status.HTTP_201_CREATED)
def send_message(
    session_id: int,
    data: MessageIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    ai: Analyzer = Depends(get_ai_service),
):
    # Rate limit: at most CHAT_MESSAGES_PER_MINUTE messages per user (HTTP 429 after that).
    limiter.hit(f"chat:{user.id}", settings.chat_messages_per_minute, 60)
    # 1. Check ownership and read the user's language (ar/en).
    session = _own_session(db, session_id, user)
    language = user.language.value

    # 2. Context = previous messages of this session (before saving the new one).
    previous = db.scalars(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.id.desc())
        .limit(CONTEXT_MESSAGES)
    ).all()
    history = [
        ("user" if m.sender == Sender.USER else "assistant", m.content) for m in reversed(previous)
    ]

    # 3. Save the new user message (the first message also becomes the session title).
    user_msg = Message(session_id=session.id, sender=Sender.USER, content=data.content)
    db.add(user_msg)
    if not session.title:
        session.title = data.content[:50]

    # 4. Local keyword check for crisis phrases (works even without the AI).
    keyword_hit = keyword_risk_check(data.content)
    # 5. One AI call -> emotion, risk level and reply.
    try:
        result = ai.analyze(data.content, history, language)
    except LLMError:
        # AI failed: safe fallback reply, risk comes from the keywords only.
        result = AnalysisResult(
            emotion=Emotion.NEUTRAL,
            risk_level=RiskLevel.HIGH if keyword_hit else RiskLevel.NONE,
            reply=fallback_reply(language),
        )
    # 6. Safety rule: if a keyword matched, risk is HIGH whatever the AI said.
    if keyword_hit:
        result.risk_level = RiskLevel.HIGH          # keywords always win

    # 7. Store the analysis on the user message and save the bot reply.
    user_msg.emotion = result.emotion
    user_msg.risk_level = result.risk_level
    bot_msg = Message(session_id=session.id, sender=Sender.BOT, content=result.reply)
    db.add(bot_msg)
    db.flush()                                      # gives user_msg an id for the flag below

    # 8. High risk: open a case for a therapist (RiskFlag) and build the crisis notice.
    crisis = None
    if result.risk_level == RiskLevel.HIGH:
        db.add(RiskFlag(
            message_id=user_msg.id,
            source=FlagSource.KEYWORD if keyword_hit else FlagSource.LLM,
        ))
        # Hotline numbers come from the CRISIS_HOTLINES setting, comma separated.
        hotlines = [h.strip() for h in settings.crisis_hotlines.split(",") if h.strip()]
        crisis = CrisisNoticeOut(message=CRISIS_NOTICE[language], hotlines=hotlines)

    # 9. Recommend up to 3 exercises for the emotion, then save everything at once.
    recommended = recommend(db, user, result.emotion, message=user_msg)
    db.commit()

    # 10. Send everything back to the app in one response.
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
