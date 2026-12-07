"""Central settings. Override with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("NETRACARE_DATA_DIR", ROOT / "data"))
DB_URL = os.getenv("NETRACARE_DB_URL", f"sqlite:///{ROOT / 'backend' / 'netracare.db'}")

CLINIC_TZ = "Asia/Kolkata"
# Fixed "now" for testing, e.g. NOW_OVERRIDE=2026-11-02T10:00 (clinic local time).
NOW_OVERRIDE = os.getenv("NOW_OVERRIDE") or None

SLOT_STEP_MIN = 10
DURATION_MIN = {"new": 20, "follow_up": 10}
# (name, start, end) in minutes after midnight. 13:00-14:00 is lunch.
SESSIONS = {"AM": (9 * 60, 13 * 60), "PM": (14 * 60, 18 * 60)}
BOOKING_WINDOW_DAYS = 30
CANCEL_CUTOFF_HOURS = 2

CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"]
