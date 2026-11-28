"""Step 2: an H agent reads Realtime Trains and reports how late the user's train was.

Run:  python -m agents.detect_delay          (uses DEMO_MODE from .env; default true -> demo/delay.json)
      DEMO_MODE=false python -m agents.detect_delay   (real H agent)
If the live agent fails for any reason, we fall back to demo/delay.json so the demo never breaks.
"""
import json
import sys
from typing import Callable, Optional, Tuple

from agents import config
from agents.prompts import detect_delay_prompt
from agents.schemas import DelayCheck, Journey

DEMO_DELAY_FILE = config.DEMO_DIR / "delay.json"


def rtt_search_url(journey: Journey) -> str:
    hhmm = journey.scheduled_departure.replace(":", "")
    return (
        f"{config.LIVE_TIMES_URL}/search/simple/gb-nr:{journey.origin_crs}"
        f"/to/gb-nr:{journey.destination_crs}/{journey.date}/{hhmm}"
    )


def demo_delay() -> DelayCheck:
    return DelayCheck(**json.loads(DEMO_DELAY_FILE.read_text()))


def check_delay_live(journey: Journey, on_session: Optional[Callable[[str, str], None]] = None) -> DelayCheck:
    """Run the H agent. on_session(session_id, agent_view_url) is called as soon as the session exists."""
    from hai_agents import Client

    session = Client().start_session(
        agent=config.H_AGENT,
        messages=detect_delay_prompt(journey),
        answer_schema=DelayCheck,
        overrides={"agent.environments[kind=web].start_url": rtt_search_url(journey)},
        max_time_s=300,
        timezone="Europe/London",
    )
    if on_session:
        on_session(session.id, session.get().agent_view_url)
    result = session.wait_for_completion()
    if not isinstance(result.answer, DelayCheck):
        raise RuntimeError(f"Agent did not return a DelayCheck: {result.status} {result.error}")
    return result.answer


def check_delay(journey: Journey, on_session=None) -> Tuple[DelayCheck, str]:
    """Returns (delay, source) where source is 'demo', 'live' or 'demo-fallback'."""
    if config.DEMO_MODE or not config.HAI_API_KEY:
        return demo_delay(), "demo"
    try:
        return check_delay_live(journey, on_session), "live"
    except Exception as err:  # never break the demo
        print(f"Live delay check failed ({err}); using demo/delay.json")
        return demo_delay(), "demo-fallback"


if __name__ == "__main__":
    from agents.compensation import estimate
    from demo.seed import load_seed

    _, journeys = load_seed()
    j = journeys[0]
    print("Realtime Trains URL:", rtt_search_url(j))
    delay, source = check_delay(j, on_session=lambda sid, url: print(f"Session {sid}\nWatch live: {url}"))
    print(f"Source: {source}")
    print(delay.model_dump_json(indent=2))
    print("Compensation:", estimate(delay.delay_minutes, j.ticket_price_gbp, j.date, delay.cancelled))
    sys.exit(0)
