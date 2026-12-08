"""What each search finds for a question. Staff only."""
import logging

from fastapi import APIRouter, Depends, Query

from .. import rag
from ..auth import User, require_role
from ..rules import Refusal
from ..schemas import SearchDebugOut

log = logging.getLogger(__name__)
router = APIRouter(tags=["search"])


@router.get("/staff/search-debug", response_model=SearchDebugOut)
def search_debug(q: str = Query(max_length=500), _: User = Depends(require_role("staff"))):
    if not q.strip():
        raise Refusal("QUERY_REQUIRED", "Please type a question to search for.", 422)
    try:
        return rag.search_debug(q.strip())
    except Exception as exc:  # usually: the index has not been built
        log.warning("Search debug unavailable: %s", type(exc).__name__)
        raise Refusal("SEARCH_UNAVAILABLE", "Search is unavailable. Has the index been built?", 503)
