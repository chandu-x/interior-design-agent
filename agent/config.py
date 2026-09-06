"""Central config and paths."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DB_PATH = ROOT / "interior_company_catalog.db"

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
AGENT_MODEL = os.getenv("AGENT_MODEL", "mistral-large-latest")
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "mistral-small-latest")

# Mock mode lets the whole system run with no API key.
USE_MOCK = os.getenv("USE_MOCK", "true").lower() in ("1", "true", "yes")

# We scope the agent to Living Room, deep. Other rooms are handled
# as out-of-primary-scope (the agent says so honestly).
PRIMARY_ROOM = "Living Room"

# Layout heuristic: fraction of floor area that furniture footprints
# may occupy before the room feels cramped (rest is circulation).
MAX_FOOTPRINT_RATIO = 0.45

# Minimum seconds between real Mistral API calls (free tier ~1 req/s).
# Raise it if you still hit rate limits; lower it on a paid tier.
MIN_API_INTERVAL_S = float(os.getenv("MIN_API_INTERVAL_S", "1.1"))
