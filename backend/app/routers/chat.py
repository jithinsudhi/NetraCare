"""Patient chat. The graph (agent.py) does the work; this checks the request and maps failures.

Nothing about a conversation is saved to the database, except what the tools do and urgent cases.
"""
import logging
import re

from fastapi import APIRouter, Depends

from .. import agent, tracing
from ..auth import User, require_role
from ..rules import Refusal
from ..schemas import ChatOut, ChatRequest

log = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

MESSAGE_MAX = 500
CHECK_UNAVAILABLE_MESSAGE = (
    "We couldn't check your message just now. Please try again, or call the clinic if it's urgent."
)
CHAT_UNAVAILABLE_MESSAGE = "Sorry, I can't answer just now. Please try again, or ask Staff at the front desk."
EXPIRED_MESSAGE = "There is nothing waiting to be confirmed. Please ask again."


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatRequest, user: User = Depends(require_role("patient"))):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", body.thread_id):
        raise Refusal("INVALID_THREAD", "Please start a new chat.", 422)
    if (body.message is None) == (body.confirm is None):
        raise Refusal("MESSAGE_REQUIRED", "Send either a message or an answer to the card.", 422)
    message = None
    if body.message is not None:
        message = body.message.strip()
        if not message:
            raise Refusal("MESSAGE_REQUIRED", "Please type a message.", 422)
        if len(message) > MESSAGE_MAX:
            raise Refusal("MESSAGE_TOO_LONG", f"Please keep your message to {MESSAGE_MAX} characters or fewer.", 422)
    try:
        said = {"message": message} if body.confirm is None else {"confirm": body.confirm}
        with tracing.trace("chat turn", feature="chat", role="patient", input=said,
                           patient_id=user.patient_id) as traced:
            traced["output"] = agent.respond(user.patient_id, body.thread_id, message=message, confirm=body.confirm)
        return traced["output"]
    except agent.CheckFailed:
        raise Refusal("CHECK_UNAVAILABLE", CHECK_UNAVAILABLE_MESSAGE, 503)
    except agent.NothingPending:
        raise Refusal("NOTHING_PENDING", EXPIRED_MESSAGE, 409)
    except Exception as exc:  # timeout, API error, no key
        log.warning("Chat unavailable: %s", type(exc).__name__)
        raise Refusal("CHAT_UNAVAILABLE", CHAT_UNAVAILABLE_MESSAGE, 503)
