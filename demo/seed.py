"""Load the fake demo user. 'AUTO_YESTERDAY' dates become yesterday so the claim is always inside the 28-day window."""
import json
from datetime import date, timedelta
from pathlib import Path

from agents.schemas import Journey, UserProfile

SEED_FILE = Path(__file__).resolve().parent / "seed_user.json"


def load_seed():
    data = json.loads(SEED_FILE.read_text())
    profile = UserProfile(**data["profile"])
    journeys = []
    for j in data["journeys"]:
        if j.get("date") == "AUTO_YESTERDAY":
            j["date"] = (date.today() - timedelta(days=1)).isoformat()
        journeys.append(Journey(**j))
    return profile, journeys
