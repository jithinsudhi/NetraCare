"""Eval mode: its own database, the fixed clock and paced model calls.

Import this before anything from the app. It always overrides the database and the clock, so an eval
can never touch your normal data.
"""
import logging
import os
import sys
import time
import warnings
from contextvars import ContextVar
from pathlib import Path

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
DB_PATH = EVALS / "eval.db"
NOW = "2026-11-02T10:00"

os.environ["NOW_OVERRIDE"] = os.environ["CLINIC_NOW"] = NOW
os.environ["NETRACARE_DB_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["OPIK_PROJECT_NAME"] = "netracare-evals"
sys.path.insert(0, str(ROOT / "backend"))
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)  # failures are reported per row

from langchain_core.callbacks import BaseCallbackHandler  # noqa: E402
from langchain_core.rate_limiters import InMemoryRateLimiter  # noqa: E402
from langchain_core.tracers.context import register_configure_hook  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from app import config, llm, loader  # noqa: E402

config = config  # the suites read the lab address from here
from app.db import engine, init_db  # noqa: E402


class _Pacer(InMemoryRateLimiter):
    """Keeps under the provider's rate limit, and remembers the waiting so latency leaves it out."""

    waited = 0.0

    def acquire(self, *, blocking: bool = True) -> bool:
        started = time.monotonic()
        try:
            return super().acquire(blocking=blocking)
        finally:
            self.waited += time.monotonic() - started


class _Usage(BaseCallbackHandler):
    """Counts model calls and tokens."""

    calls = tokens = 0

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        for generations in response.generations:
            for g in generations:
                usage = getattr(getattr(g, "message", None), "usage_metadata", None) or {}
                self.tokens += usage.get("total_tokens", 0)


pacer = _Pacer(
    requests_per_second=float(os.getenv("EVAL_REQUESTS_PER_MINUTE") or 14) / 60,
    check_every_n_seconds=0.1, max_bucket_size=1,
)
usage = _Usage()
# A default value, so the request threads of the test client see it too.
register_configure_hook(ContextVar("netracare_eval_usage", default=usage), inheritable=True)

_chat_model = llm.chat_model


def _paced_model(temperature, model=None):
    built = _chat_model(temperature, model)
    built.rate_limiter = pacer
    return built


llm.chat_model = _paced_model


def fresh_database() -> None:
    """The seed of the data pack 4 README: core files, the stretch appointments and the past visits."""
    assert engine.url.database == DB_PATH.as_posix(), "evals must only use the eval database"
    SQLModel.metadata.drop_all(engine)
    init_db()
    with Session(engine) as session:
        loader.load_core(session)
        loader.load_seed_appointments(session)
        loader.load_pack2(session)
