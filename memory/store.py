"""Local JSON store for profile, journeys and claim history (the Cognee layer, step 4, sits on top behind a flag)."""
import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from demo.seed import load_seed

DATA_FILE = Path(__file__).resolve().parent / "data" / "claims.json"
_lock = threading.Lock()


class Store:
    def __init__(self) -> None:
        self.profile, self.journeys = load_seed()
        self.claims: Dict[str, Dict[str, Any]] = {}
        if DATA_FILE.exists():
            self.claims = json.loads(DATA_FILE.read_text())

    def journey(self, journey_id: Optional[str] = None):
        if journey_id is None:
            return self.journeys[0]
        return next((j for j in self.journeys if j.id == journey_id), None)

    def get_profile(self) -> Dict[str, Any]:
        return self.profile.model_dump()

    def get_journey(self, journey_id: str) -> Optional[Dict[str, Any]]:
        journey = self.journey(journey_id)
        if journey is None:
            return None
        data = journey.model_dump()
        latest = next((c for c in self.history() if c.get("journey_id") == journey_id and c.get("delay")), None)
        if latest:
            data["delay_minutes"] = latest["delay"]["delay_minutes"]
            data["actual_arrival"] = latest["delay"].get("actual_arrival")
        return data

    def save_claim(self, claim_id: str, **fields: Any) -> Dict[str, Any]:
        with _lock:
            claim = self.claims.setdefault(claim_id, {"id": claim_id})
            claim.update(fields)
            DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
            DATA_FILE.write_text(json.dumps(self.claims, indent=2, default=str))
            return dict(claim)

    def claim(self, claim_id: str) -> Optional[Dict[str, Any]]:
        return self.claims.get(claim_id)

    def history(self) -> List[Dict[str, Any]]:
        return sorted(self.claims.values(), key=lambda c: c.get("created_at", ""), reverse=True)


store = Store()
