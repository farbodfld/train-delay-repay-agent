"""Shared settings, read from environment variables / .env (never hard-code keys)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # python-dotenv is optional
    pass

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"


def flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


DEMO_MODE = flag("DEMO_MODE", True)
H_AGENT = os.getenv("H_AGENT", "h/web-surfer-flash")
CLAIM_FORM_URL = os.getenv(
    "CLAIM_FORM_URL", "https://greateranglia.delayrepaycompensation.com/index.cfm?action=myclaims.add"
)
LIVE_TIMES_URL = os.getenv("LIVE_TIMES_URL", "https://www.realtimetrains.co.uk")
HAI_API_KEY = os.getenv("HAI_API_KEY", "")
USE_CUSTOM_TOOLS = flag("USE_CUSTOM_TOOLS", True)
USE_COGNEE = flag("USE_COGNEE", False)
USE_ELEVENLABS = flag("USE_ELEVENLABS", False)
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_AGENT_ID = os.getenv("ELEVENLABS_AGENT_ID", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
