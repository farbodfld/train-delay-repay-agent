"""Configure the ElevenLabs voice agent for DelayBack (prompt, first message, client tools).

Run once:  python infra/setup_elevenlabs_agent.py
Needs ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID in .env. Safe to re-run: tools are matched by name and updated.
"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agents import config  # noqa: E402

API = "https://api.elevenlabs.io/v1/convai"
HEADERS = {"xi-api-key": config.ELEVENLABS_API_KEY}

FIRST_MESSAGE = (
    "Hi {{passenger_name}}, I'm DelayBack. I keep an eye on your {{departure_time}} train from {{origin}} "
    "to {{destination}}. Shall I check how it ran on {{journey_date}}?"
)

PROMPT = """You are DelayBack, a friendly voice assistant for UK rail passengers. You get people their Delay Repay
compensation without them having to fill in any forms. Speak naturally, in British English, one or two short sentences
at a time.

What you can do (client tools, they run in the user's app):
- check_delay: checks the real arrival time of the user's saved train on Realtime Trains. It takes about a minute.
  Before calling it, say something like "Let me check that for you, it takes about a minute."
- approve_claim: starts the computer-use agent that fills in the real Greater Anglia Delay Repay form. Call it only
  after the user clearly says yes. It takes a few minutes; tell the user you'll let them know when it's ready.
- decline_claim: the user does not want to claim.
- get_status: the latest status of the delay check or the claim form. Use it when the user asks how it's going,
  or when check_delay said it is still running.
- open_filled_form: opens the filled form for the user once the status says it is ready.
- get_claim_history: what the user has claimed so far.

Rules:
- Never say a claim was submitted. You and the agent never submit. The user checks the filled form, ticks the captcha
  and presses Submit themselves.
- Only offer a claim if check_delay says the train was eligible (15 minutes late or more, within 28 days).
- Say money as "about ten pounds sixty-two" style amounts, and minutes as numbers.
- Messages that start with "[App update]" come from the app, not the user. Tell the user the news in one sentence.
"""

TOOLS = [
    ("check_delay", "Check how late the user's saved train was, using live data from Realtime Trains. Takes about a minute.", 120, True),
    ("approve_claim", "The user said yes: start filling in the Delay Repay claim form for them.", 20, False),
    ("decline_claim", "The user does not want to claim.", 10, False),
    ("get_status", "Get the latest status of the delay check or the claim form.", 10, False),
    ("open_filled_form", "Open the filled claim form for the user to check and submit.", 10, False),
    ("get_claim_history", "Summarise the user's Delay Repay claims so far.", 20, False),
]


def tool_config(name, description, timeout, pre_speech):
    return {
        "type": "client",
        "name": name,
        "description": description,
        "expects_response": True,
        "response_timeout_secs": timeout,
        "force_pre_tool_speech": pre_speech,
        "parameters": None,
    }


def main() -> None:
    if not (config.ELEVENLABS_API_KEY and config.ELEVENLABS_AGENT_ID):
        sys.exit("Set ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID in .env first.")
    with httpx.Client(headers=HEADERS, timeout=30) as http:
        agent = http.get(f"{API}/agents/{config.ELEVENLABS_AGENT_ID}").json()
        current_ids = agent["conversation_config"]["agent"]["prompt"].get("tool_ids") or []
        existing = {}
        for tid in current_ids:
            t = http.get(f"{API}/tools/{tid}").json()
            existing[t["tool_config"]["name"]] = tid

        tool_ids = []
        for name, desc, timeout, pre in TOOLS:
            cfg = tool_config(name, desc, timeout, pre)
            if name in existing:
                r = http.patch(f"{API}/tools/{existing[name]}", json={"tool_config": cfg})
                tid = existing[name]
            else:
                r = http.post(f"{API}/tools", json={"tool_config": cfg})
                tid = r.json().get("id") if r.status_code < 300 else None
            print(f"{name}: {r.status_code}" + ("" if r.status_code < 300 else f" {r.text[:300]}"))
            if tid:
                tool_ids.append(tid)

        patch = {
            "conversation_config": {
                "agent": {
                    "first_message": FIRST_MESSAGE,
                    "prompt": {"prompt": PROMPT, "tool_ids": tool_ids},
                },
                "conversation": {"max_duration_seconds": 1200},
            }
        }
        r = http.patch(f"{API}/agents/{config.ELEVENLABS_AGENT_ID}", json=patch)
        print(f"agent: {r.status_code}" + ("" if r.status_code < 300 else f" {r.text[:500]}"))


if __name__ == "__main__":
    main()
