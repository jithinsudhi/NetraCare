"""Central settings. Override with environment variables."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
# Real environment variables win over the file.
load_dotenv(ROOT / "backend" / ".env")

DATA_DIR = Path(os.getenv("NETRACARE_DATA_DIR", ROOT / "data"))
DB_URL = os.getenv("NETRACARE_DB_URL", f"sqlite:///{ROOT / 'backend' / 'netracare.db'}")

CLINIC_TZ = "Asia/Kolkata"
# Fixed "now" for testing, e.g. NOW_OVERRIDE=2026-11-02T10:00 (clinic local time).
NOW_OVERRIDE = os.getenv("NOW_OVERRIDE") or os.getenv("CLINIC_NOW") or None
# Past visits and profiles (data pack 2). Tests turn this off: the history changes follow-up results.
LOAD_PACK2 = os.getenv("NETRACARE_LOAD_PACK2", "1") != "0"

# LLM settings. The API key (GOOGLE_API_KEY) is read from the environment by the provider package.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "google_genai")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS") or 15)
# Patient chat (Iteration 3). Changing the embedding model means rebuilding the index.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "models/gemini-embedding-001"
# Iteration 6: agent skills, the partner lab, and the MCP server.
SKILLS_DIR = Path(os.getenv("NETRACARE_SKILLS_DIR", ROOT / "skills"))
# Empty turns the connection off. The lab server is the ready-made one in partner-lab/.
LAB_MCP_URL = os.getenv("LAB_MCP_URL", "http://localhost:8002/mcp")
LAB_TIMEOUT_SECONDS = float(os.getenv("LAB_TIMEOUT_SECONDS") or 6)
MCP_PORT = int(os.getenv("MCP_PORT") or 8001)
INDEX_DIR = Path(os.getenv("NETRACARE_INDEX_DIR", ROOT / "backend" / "chroma_index"))

SLOT_STEP_MIN = 10
DURATION_MIN = {"new": 20, "follow_up": 10}
# (name, start, end) in minutes after midnight. 13:00-14:00 is lunch.
SESSIONS = {"AM": (9 * 60, 13 * 60), "PM": (14 * 60, 18 * 60)}
BOOKING_WINDOW_DAYS = 30
CANCEL_CUTOFF_HOURS = 2

CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"]
