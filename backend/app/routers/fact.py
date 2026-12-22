from fastapi import APIRouter, Depends

from .. import llm, tracing
from ..auth import User, require_role
from ..schemas import FactOut

router = APIRouter(tags=["fact"])

PREVIOUS_MAX = 500


@router.get("/fact-of-the-day", response_model=FactOut)
def fact_of_the_day(previous: str = "", user: User = Depends(require_role("patient"))):
    # No patient data goes to the model: only the fact already on screen.
    with tracing.trace("fact of the day", feature="fact", role="patient",
                       input={"previous": previous[:PREVIOUS_MAX]}) as traced:
        fact, fallback = llm.fact_of_the_day(previous[:PREVIOUS_MAX])
        traced["output"] = {"fact": fact, "fallback": fallback}
    return FactOut(fact=fact, caveat=llm.FACT_CAVEAT, fallback=fallback)
