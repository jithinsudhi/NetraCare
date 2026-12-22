"""The partner lab: CityCare Hospital Lab's MCP server, used as one more tool of the Patient assistant.

At startup connect() loads the lab's tools with langchain-mcp-adapters. The agent always has a get_lab_test_info
tool: if the lab is not running, the tool says so and the chat works as before. A lab that starts later is
picked up on the next question.
"""
import asyncio
import concurrent.futures
import json
import logging

from langchain_core.tools import tool

from . import config

log = logging.getLogger(__name__)

NAME = "get_lab_test_info"
UNAVAILABLE_MESSAGE = "I can't check CityCare Lab just now. Please ask Staff at the front desk."
SOURCE_LABEL = "CityCare Lab (partner)"

_remote = None  # the lab's own tool, as loaded by the adapters


def enabled() -> bool:
    return bool(config.LAB_MCP_URL.strip())


async def _load():
    """Connect and load the lab's tool. Raises if the lab can't be reached."""
    global _remote
    from langchain_mcp_adapters.client import MultiServerMCPClient

    client = MultiServerMCPClient({"citycare_lab": {"url": config.LAB_MCP_URL, "transport": "streamable_http"}})
    tools = await asyncio.wait_for(client.get_tools(), config.LAB_TIMEOUT_SECONDS)
    found = next((t for t in tools if t.name == NAME), None)
    if found is None:
        raise RuntimeError(f"the lab has no {NAME} tool")
    _remote = found
    # The model reads the lab's own description of its tool.
    get_lab_test_info.description = found.description or get_lab_test_info.description
    return found


async def connect() -> bool:
    """At startup. Never raises: a lab that is down must not stop the app."""
    if not enabled():
        return False
    try:
        await _load()
        log.info("Connected to the partner lab at %s", config.LAB_MCP_URL)
        return True
    except Exception as exc:
        log.warning("Partner lab not available at startup (%s): %s", config.LAB_MCP_URL, type(exc).__name__)
        return False


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)


async def _invoke(test: str) -> dict:
    """Ask the lab. The result is the lab's own JSON answer."""
    remote = _remote or await _load()
    result = await asyncio.wait_for(remote.ainvoke({"test": test}), config.LAB_TIMEOUT_SECONDS)
    return json.loads(_text(result))


def _ask(test: str) -> dict:
    # A thread of its own: the tool may be called from a thread that already runs an event loop.
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, _invoke(test)).result(timeout=config.LAB_TIMEOUT_SECONDS + 2)


@tool(response_format="content_and_artifact")
def get_lab_test_info(test: str = ""):
    """Information about a blood or urine test at CityCare Hospital Lab, NetraCare's partner lab: fasting rules, report time and indicative price, plus the lab's address, timings and home collection. Give the test name in plain words, or leave it empty for the lab's details and its list of tests."""
    try:
        if not enabled():
            raise RuntimeError("no lab address set")
        answer = _ask(test)
    except Exception as exc:
        log.warning("Partner lab call failed: %s", type(exc).__name__)
        return (json.dumps({"result": "unavailable", "message": UNAVAILABLE_MESSAGE}),
                {"kind": "lab", "available": False})
    return json.dumps(answer, ensure_ascii=False), {"kind": "lab", "available": True}
