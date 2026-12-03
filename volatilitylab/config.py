"""Central configuration. No secrets live in code; they come from the environment or Streamlit secrets."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
RESEARCH_DIR = ROOT / "docs" / "research"

APP_NAME = "VolatilityLab"
DEFAULT_SYMBOL = "BTC"

# Network behaviour
HTTP_CONNECT_TIMEOUT = 4
HTTP_READ_TIMEOUT = 12
USER_AGENT = "VolatilityLab/2.0 (+research; contact via app)"
ALLOWED_HTTP_HOSTS = frozenset(
    {
        "api.coingecko.com",
        "pro-api.coingecko.com",
        "openrouter.ai",
        "integrate.api.nvidia.com",
    }
)

# Cache lifetimes (seconds)
TTL_HISTORY = 600
TTL_QUOTE = 20
TTL_MARKETS = 300
TTL_UNIVERSE = 3600

# Simulation limits keep the app responsive on small hosts
MIN_OBSERVATIONS = 120
MAX_HORIZON_DAYS = 365
MAX_PATHS = 5000
MAX_FIT_OBSERVATIONS = 1500  # most recent N returns used for model fitting

# Upload limits
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_UPLOAD_ROWS = 50_000

# Assistant limits
ASSISTANT_MAX_INPUT_CHARS = 800
ASSISTANT_MAX_TURNS = 8
ASSISTANT_RATE_LIMIT = (20, 600)  # messages per window seconds

# Contact form limits
CONTACT_COOLDOWN_SECONDS = 90
CONTACT_DAILY_CAP = 60


def get_secret(key: str, default: str = "") -> str:
    """Read a setting from Streamlit secrets first, then the environment. Never log the result."""
    try:
        import streamlit as st

        value = st.secrets.get(key)
        if value:
            return str(value)
    except Exception:  # secrets file absent or Streamlit not running
        pass
    return os.getenv(key, default) or default
