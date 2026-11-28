"""Step 1 spike: an H agent fills the real Greater Anglia Delay Repay form with FAKE data and stops before Submit.

Run:  python -m agents.spike_fill_claim
Needs HAI_API_KEY in .env. It prints the live Agent View link so you can watch the cloud browser.
The agent never submits: the prompt forbids it, and this script never sends a "submit" message.
"""
import json
import sys
import time

from hai_agents import AnswerValidationError, Client

from agents import config
from agents.prompts import fill_claim_prompt
from agents.schemas import ClaimFormResult
from agents.session_files import upload_ticket_image
from demo.seed import load_seed


def main() -> int:
    if not config.HAI_API_KEY:
        print("HAI_API_KEY is missing. Put it in .env (see .env.example).")
        return 1

    profile, journeys = load_seed()
    journey = journeys[0]
    client = Client()

    session = client.start_session(
        agent=config.H_AGENT,
        messages=fill_claim_prompt(profile, journey, delay_minutes=34),
        answer_schema=ClaimFormResult,
        overrides={"agent.environments[kind=web].start_url": config.CLAIM_FORM_URL},
        max_time_s=900,
        idle_timeout_s=600,  # keep the browser open afterwards so a human can review it
        timezone="Europe/London",
    )
    print(f"Session: {session.id}")
    print(f"Watch live: {session.get().agent_view_url}")
    print("Ticket image:", upload_ticket_image(client, session.id, journey))

    started = time.time()
    for event in session.stream():
        print(f"[{time.time() - started:5.0f}s] {event.type}")

    try:
        result = session.wait_for_completion()
    except AnswerValidationError as err:
        print("Agent answered, but not in the expected format:", err.raw)
        return 2

    print(f"Status: {result.status}")
    if result.error:
        print(f"Error: {result.error_code} {result.error}")
    answer = result.answer
    if isinstance(answer, ClaimFormResult):
        print(json.dumps(answer.model_dump(), indent=2))
    else:
        print(answer)
    print("Nothing was submitted. Open the Agent View link to review the filled form.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
