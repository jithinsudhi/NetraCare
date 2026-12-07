import datetime as dt
from zoneinfo import ZoneInfo

from . import config


def now() -> dt.datetime:
    """Current clinic-local time as a naive datetime. Honours NOW_OVERRIDE."""
    if config.NOW_OVERRIDE:
        return dt.datetime.fromisoformat(config.NOW_OVERRIDE)
    return dt.datetime.now(ZoneInfo(config.CLINIC_TZ)).replace(tzinfo=None, microsecond=0)
