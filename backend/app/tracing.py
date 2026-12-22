"""Tracing to Opik. The only file in the app that imports it.

Off unless OPIK_API_KEY (Opik cloud) or OPIK_URL_OVERRIDE (self-hosted) is set. A tracing failure is
logged and ignored: it must never change what a request does.

trace() opens one Opik trace. Every LangChain call inside it (graph nodes, model calls, tool calls,
retrievers) is added to it by LangChain's own callback hook, so no chain needs to know about tracing.
"""
import contextlib
import logging
import os
from contextvars import ContextVar
from typing import Optional

from langchain_core.tracers.context import register_configure_hook

log = logging.getLogger(__name__)

_handler: ContextVar = ContextVar("netracare_opik_handler", default=None)
register_configure_hook(_handler, inheritable=True)


def enabled() -> bool:
    return any((os.getenv(name) or "").strip() for name in ("OPIK_API_KEY", "OPIK_URL_OVERRIDE"))


def project() -> str:
    return (os.getenv("OPIK_PROJECT_NAME") or "").strip() or "netracare-dev"


def _start(name: str, input_: dict, tags: list[str], metadata: dict) -> list:
    """Enter the Opik contexts. Returns them, innermost last."""
    import opik
    from opik import opik_context
    from opik.integrations.langchain import OpikTracer

    entered = []
    # Inside an eval experiment there is a trace already: add to it instead of starting another.
    if opik_context.get_current_trace_data() is None:
        context = opik.start_as_current_trace(
            name, input=input_, tags=tags, metadata=metadata, project_name=project(),
        )
        data = context.__enter__()
        entered.append((context, data))
    _handler.set(OpikTracer(project_name=project()))
    return entered


@contextlib.contextmanager
def trace(name: str, *, feature: str, role: str, input: dict, patient_id: Optional[str] = None):
    """Trace one piece of work. Put the result in the yielded dict under "output"."""
    result: dict = {}
    if not enabled() or _handler.get() is not None:  # off, or already inside a trace
        yield result
        return

    entered, failure = [], None
    try:
        metadata = {"feature": feature, "role": role, **({"patient_id": patient_id} if patient_id else {})}
        entered = _start(name, input, [feature, role], metadata)
    except Exception as exc:
        log.warning("Tracing unavailable: %s", type(exc).__name__)
    try:
        yield result
    except BaseException as exc:
        failure = exc
        raise
    finally:
        _handler.set(None)
        for context, data in reversed(entered):
            try:
                if "output" in result:
                    output = result["output"]
                    data.output = output if isinstance(output, dict) else {"output": output}
                if failure is None:
                    context.__exit__(None, None, None)
                else:  # records the error on the trace; the caller still gets the original exception
                    context.__exit__(type(failure), failure, failure.__traceback__)
            except Exception as exc:
                if exc is not failure:
                    log.warning("Tracing unavailable: %s", type(exc).__name__)


def flush() -> None:
    """Send anything still queued, before a script or the server exits."""
    if not enabled():
        return
    try:
        import opik

        opik.flush_tracker()
    except Exception as exc:
        log.warning("Tracing flush failed: %s", type(exc).__name__)
