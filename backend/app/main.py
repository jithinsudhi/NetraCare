from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from . import config, lab, tracing
from .db import engine, init_db
from .loader import load_core, load_pack2
from .routers import appointments, approvals, auth, chat, doctors, fact, search_debug, slots, summary, urgent
from .rules import Refusal


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with Session(engine) as session:
        load_core(session)  # idempotent; appointments are left alone
        if config.LOAD_PACK2:
            load_pack2(session)  # insert-only
    await lab.connect()  # the partner lab may be down: the chat still works
    yield
    tracing.flush()


app = FastAPI(title="NetraCare", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"],
)


@app.exception_handler(Refusal)
async def refusal_handler(_: Request, exc: Refusal):
    content = {"allowed": False, "outcome": exc.outcome, "reason_code": exc.code, "message": exc.message}
    # Set by the booking endpoint when the reason was a red flag and the booking was still refused.
    emergency = getattr(exc, "emergency_message", None)
    if emergency:
        content["emergency_message"] = emergency
    return JSONResponse(status_code=exc.status_code, content=content)


for r in (auth, doctors, slots, appointments, fact, urgent, summary, chat, search_debug, approvals):
    app.include_router(r.router)
