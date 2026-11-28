"""DelayBack API. Run:  uvicorn backend.main:app --reload --port 8000   then open http://localhost:8000

Flow: /check (detect delay) -> /claim (H agent fills the form, stops before Submit) -> /approve or /decline.
/approve NEVER submits anything: it hands the filled form to the user, who checks it and submits it themselves.
"""
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents import config
from agents.compensation import estimate
from agents.detect_delay import check_delay
from agents.fill_claim import fill_claim, simulated_fill
from backend.tools import CLAIM_TOOLS
from memory import cognee_memory
from memory.store import store

app = FastAPI(title="DelayBack")


@app.on_event("startup")
def _seed_memory() -> None:
    cognee_memory.seed(store.get_profile(), [j.model_dump() for j in store.journeys])


def record(case_id: str, event: str, **fields):
    """Save to the JSON store and mirror the event into Cognee (if enabled)."""
    case = store.save_claim(case_id, **fields)
    cognee_memory.remember_claim_event(case, event)
    return case
FRONTEND = config.ROOT / "frontend"


class CaseRequest(BaseModel):
    id: str


class CheckRequest(BaseModel):
    journey_id: Optional[str] = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_check(case_id: str, journey_id: Optional[str]) -> None:
    journey = store.journey(journey_id)
    try:
        delay, source = check_delay(
            journey, on_session=lambda sid, url: store.save_claim(case_id, check_session_id=sid, check_view_url=url)
        )
        comp = estimate(delay.delay_minutes, journey.ticket_price_gbp, journey.date, delay.cancelled)
        record(
            case_id,
            "delay detected" if comp["eligible"] else "checked, nothing to claim",
            status="delayed" if comp["eligible"] else "not_eligible",
            delay=delay.model_dump(),
            delay_source=source,
            compensation=comp,
        )
    except Exception as err:
        store.save_claim(case_id, status="check_failed", error=str(err))


def _run_fill(case_id: str) -> None:
    case = store.claim(case_id)
    journey = store.journey(case["journey_id"])
    try:
        if config.HAI_API_KEY:
            result = fill_claim(
                store.profile,
                journey,
                tools=CLAIM_TOOLS if config.USE_CUSTOM_TOOLS else None,
                delay_minutes=(case.get("delay") or {}).get("delay_minutes", 0),
                on_session=lambda sid, url: store.save_claim(case_id, fill_session_id=sid, agent_view_url=url),
            )
            mode = "live"
        else:
            result = simulated_fill(store.profile, journey)
            mode = "simulated"
        status = "ready_for_review" if result.ready_to_submit else "needs_attention"
        record(case_id, f"claim form filled by the agent ({status})", status=status, form=result.model_dump(),
               fill_mode=mode, filled_at=now())
    except Exception as err:
        store.save_claim(case_id, status="fill_failed", error=str(err))


@app.get("/api/state")
def state():
    return {
        "demo_mode": config.DEMO_MODE,
        "live_agent": bool(config.HAI_API_KEY),
        "profile": store.profile.model_dump(),
        "journey": store.journey().model_dump(),
        "history": store.history(),
    }


@app.post("/check")
def check(req: CheckRequest):
    journey = store.journey(req.journey_id)
    if journey is None:
        raise HTTPException(404, "Unknown journey")
    case_id = uuid.uuid4().hex[:8]
    store.save_claim(case_id, status="checking", journey_id=journey.id, journey=journey.model_dump(), created_at=now())
    threading.Thread(target=_run_check, args=(case_id, journey.id), daemon=True).start()
    return {"id": case_id, "status": "checking"}


@app.post("/claim")
def claim(req: CaseRequest):
    case = store.claim(req.id)
    if case is None:
        raise HTTPException(404, "Unknown case")
    if case.get("status") != "delayed":
        raise HTTPException(409, f"Case is '{case.get('status')}', not 'delayed'")
    store.save_claim(req.id, status="filling", decision="approved_to_fill")
    threading.Thread(target=_run_fill, args=(req.id,), daemon=True).start()
    return {"id": req.id, "status": "filling"}


@app.post("/approve")
def approve(req: CaseRequest):
    """The user says yes. We never submit: the filled form is handed over for the user to check and submit."""
    case = store.claim(req.id)
    if case is None:
        raise HTTPException(404, "Unknown case")
    if case.get("status") == "delayed":  # voice/approve before filling = "yes, fill it for me"
        return claim(req)
    if case.get("status") not in {"ready_for_review", "needs_attention"}:
        raise HTTPException(409, f"Case is '{case.get('status')}'")
    return record(
        req.id,
        "user approved; form handed to the user to submit",
        status="handed_to_user",
        message="Check the filled form in the live view, solve the captcha and press Submit yourself.",
    )


@app.post("/decline")
def decline(req: CaseRequest):
    if store.claim(req.id) is None:
        raise HTTPException(404, "Unknown case")
    return record(req.id, "user declined", status="declined")


@app.get("/status/{case_id}")
def status(case_id: str):
    case = store.claim(case_id)
    if case is None:
        raise HTTPException(404, "Unknown case")
    return case


@app.get("/api/voice-config")
def voice_config():
    """Which voice mode the page should use: ElevenLabs Conversational Agent, ElevenLabs TTS, or the browser's voice."""
    if config.USE_ELEVENLABS and config.ELEVENLABS_AGENT_ID:
        return {"mode": "agent", "agent_id": config.ELEVENLABS_AGENT_ID}
    if config.USE_ELEVENLABS and config.ELEVENLABS_API_KEY:
        return {"mode": "tts"}
    return {"mode": "browser"}


class TTSRequest(BaseModel):
    text: str


@app.post("/tts")
def tts(req: TTSRequest):
    """Fallback voice: ElevenLabs text-to-speech, returns MP3."""
    if not (config.USE_ELEVENLABS and config.ELEVENLABS_API_KEY):
        raise HTTPException(404, "ElevenLabs TTS is off")
    import httpx

    r = httpx.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{config.ELEVENLABS_VOICE_ID}",
        headers={"xi-api-key": config.ELEVENLABS_API_KEY},
        json={"text": req.text[:600], "model_id": "eleven_flash_v2_5"},
        timeout=30,
    )
    if r.status_code != 200:
        raise HTTPException(502, f"ElevenLabs error {r.status_code}")
    return Response(content=r.content, media_type="audio/mpeg")


class AskRequest(BaseModel):
    question: str


@app.post("/ask")
def ask(req: AskRequest):
    """Questions about past claims, answered from Cognee memory (fallback: a simple summary of the JSON history)."""
    try:
        answer = cognee_memory.ask(req.question)
    except Exception as err:
        answer = None
        print(f"[cognee] ask failed: {err}")
    if not answer:
        claims = [c for c in store.history() if c.get("compensation")]
        total = sum(c["compensation"]["amount_gbp"] for c in claims)
        answer = f"You have {len(claims)} delayed journeys on record, worth about £{total:.2f} in total."
    return {"answer": answer, "source": "cognee" if config.USE_COGNEE else "local"}


@app.get("/history")
def history():
    return store.history()


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
