from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from . import config
from .db import engine, init_db
from .loader import load_core, load_pack2
from .routers import appointments, auth, doctors, slots
from .rules import Refusal


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with Session(engine) as session:
        load_core(session)  # idempotent; appointments are left alone
        if config.LOAD_PACK2:
            load_pack2(session)  # insert-only
    yield


app = FastAPI(title="NetraCare", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"],
)


@app.exception_handler(Refusal)
async def refusal_handler(_: Request, exc: Refusal):
    return JSONResponse(
        status_code=exc.status_code,
        content={"allowed": False, "outcome": exc.outcome, "reason_code": exc.code, "message": exc.message},
    )


for r in (auth.router, doctors.router, slots.router, appointments.router):
    app.include_router(r)
