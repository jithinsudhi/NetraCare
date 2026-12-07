from fastapi import APIRouter, Depends

from .. import llm
from ..auth import User, require_role
from ..schemas import FactOut

router = APIRouter(tags=["fact"])

PREVIOUS_MAX = 500


@router.get("/fact-of-the-day", response_model=FactOut)
def fact_of_the_day(previous: str = "", user: User = Depends(require_role("patient"))):
    # No patient data goes to the model: only the fact already on screen.
    fact, fallback = llm.fact_of_the_day(previous[:PREVIOUS_MAX])
    return FactOut(fact=fact, caveat=llm.FACT_CAVEAT, fallback=fallback)
