"""Patient chat. The order of the steps is fixed here: red-flag check, rewrite, search, answer.

Nothing about a conversation is saved, except an urgent case for a red flag.
"""
import logging

from fastapi import APIRouter, Depends
from sqlmodel import Session

from .. import rag, red_flags
from ..auth import User, require_role
from ..db import get_session
from ..models import UrgentCase
from ..rules import Refusal
from ..schemas import ChatOut, ChatRequest
from .appointments import EMERGENCY_MESSAGE

log = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

MESSAGE_MAX = 500
HISTORY_MAX = 6
HISTORY_TEXT_MAX = 1000
CHECK_UNAVAILABLE_MESSAGE = (
    "We couldn't check your message just now. Please try again, or call the clinic if it's urgent."
)
CHAT_UNAVAILABLE_MESSAGE = "Sorry, I can't answer just now. Please try again, or ask Staff at the front desk."


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatRequest, user: User = Depends(require_role("patient")), session: Session = Depends(get_session)):
    message = body.message.strip()
    if not message:
        raise Refusal("MESSAGE_REQUIRED", "Please type a message.", 422)
    if len(message) > MESSAGE_MAX:
        raise Refusal("MESSAGE_TOO_LONG", f"Please keep your message to {MESSAGE_MAX} characters or fewer.", 422)

    # 1. Safety check on the patient's own words, before anything else.
    try:
        flag = red_flags.check_red_flags(message)
    except red_flags.CheckUnavailable:
        raise Refusal("CHECK_UNAVAILABLE", CHECK_UNAVAILABLE_MESSAGE, 503)
    if flag.red_flag:
        session.add(UrgentCase(
            patient_id=user.patient_id, reason=message, category=flag.category, why=flag.why, source="chat",
        ))
        session.commit()
        return ChatOut(type="emergency", text=EMERGENCY_MESSAGE)

    history = [(m.role, m.text.strip()[:HISTORY_TEXT_MAX]) for m in body.history[-HISTORY_MAX:] if m.text.strip()]
    try:
        question = rag.rewrite_question(message, history)  # 2. standalone question
        chunks = rag.hybrid_search(question)               # 3. top 4
        return ChatOut(**rag.answer_question(question, chunks))  # 4 and 5. answer, then sources from code
    except Exception as exc:  # timeout, API error, unreadable reply, no index
        log.warning("Chat unavailable: %s", type(exc).__name__)
        raise Refusal("CHAT_UNAVAILABLE", CHAT_UNAVAILABLE_MESSAGE, 503)
