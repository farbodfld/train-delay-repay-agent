"""Cognee memory layer (flag USE_COGNEE). The JSON store stays the source of truth for the form fields;
Cognee keeps a knowledge graph of the profile, journeys and every claim event so the user can ask
questions like "what have I claimed this month?". Any Cognee error is logged and ignored: it never breaks the demo.
Needs LLM_API_KEY (Cognee's default LLM provider is OpenAI)."""
import asyncio
import json
import threading
from typing import Optional

from agents import config

DATASET = "delayback"
_ready = False


def enabled() -> bool:
    return config.USE_COGNEE


def _run(coro):
    return asyncio.run(coro)


def _remember_sync(text: str) -> None:
    import cognee

    _run(cognee.remember(text, dataset_name=DATASET))


def remember(text: str) -> None:
    """Fire-and-forget: store one fact in Cognee."""
    if not enabled():
        return

    def worker():
        try:
            _remember_sync(text)
        except Exception as err:
            print(f"[cognee] remember failed: {err}")

    threading.Thread(target=worker, daemon=True).start()


def seed(profile: dict, journeys: list) -> None:
    global _ready
    if not enabled() or _ready:
        return
    _ready = True
    remember("Passenger profile: " + json.dumps(profile))
    for j in journeys:
        remember("Saved commute journey: " + json.dumps(j))


def remember_claim_event(case: dict, event: str) -> None:
    j = case.get("journey") or {}
    d = case.get("delay") or {}
    c = case.get("compensation") or {}
    remember(
        f"Delay Repay case {case.get('id')} on {j.get('date')}: {j.get('scheduled_departure')} {j.get('origin')} to "
        f"{j.get('destination')} ({j.get('operator')}), {d.get('delay_minutes', '?')} minutes late, "
        f"estimated £{c.get('amount_gbp', '?')} ({c.get('percent', '?')}%). Event: {event}."
    )


def ask(question: str) -> Optional[str]:
    if not enabled():
        return None
    import cognee

    results = _run(cognee.recall(question, datasets=[DATASET]))
    if not results:
        return None
    first = results[0]
    return getattr(first, "answer", None) or getattr(first, "text", None) or str(first)
