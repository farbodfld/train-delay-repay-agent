"""Form-filling agent used by the backend. It fills the claim form and stops before Submit. It NEVER submits:
submitting is always done by the user, in the Agent View, after checking the form."""
from typing import Callable, Optional, Sequence

from agents import config
from agents.prompts import fill_claim_prompt
from agents.session_files import upload_ticket_image
from agents.schemas import ClaimFormResult, Journey, UserProfile


def simulated_fill(profile: UserProfile, journey: Journey) -> ClaimFormResult:
    """Used when there is no HAI_API_KEY, so the UI still works end to end."""
    return ClaimFormResult(
        fields_filled=["title", "full_name", "email", "postcode", "address", "journey_date", "departure_time",
                       "from_station", "to_station", "delay_length", "ticket_reference", "ticket_price"],
        compensation_method=profile.compensation_preference,
        current_step="Confirm (simulated)",
        ready_to_submit=True,
        blocker=None,
        left_for_user=["Solve the reCAPTCHA", "Click Submit yourself"],
    )


def fill_claim(
    profile: UserProfile,
    journey: Journey,
    on_session: Optional[Callable[[str, str], None]] = None,
    tools: Optional[Sequence] = None,
    delay_minutes: int = 0,
) -> ClaimFormResult:
    from hai_agents import Client

    client = Client()
    session = client.start_session(
        agent=config.H_AGENT,
        messages=fill_claim_prompt(profile, journey, use_tools=bool(tools), delay_minutes=delay_minutes),
        answer_schema=ClaimFormResult,
        tools=list(tools) if tools else None,
        overrides={"agent.environments[kind=web].start_url": config.CLAIM_FORM_URL},
        max_time_s=900,
        idle_timeout_s=900,  # keep the filled form open so the user can review and submit it themselves
        timezone="Europe/London",
    )
    if on_session:
        on_session(session.id, session.get().agent_view_url)
    upload_ticket_image(client, session.id, journey)
    result = session.wait_for_completion()
    if not isinstance(result.answer, ClaimFormResult):
        raise RuntimeError(f"Agent ended without a summary: {result.status} {result.error_code} {result.error}")
    return normalise(result.answer)


def normalise(r: ClaimFormResult) -> ClaimFormResult:
    """The model sometimes writes blocker='None - ...' or ready_to_submit=False on the Confirm page; tidy that up."""
    if r.blocker and r.blocker.strip().lower().startswith(("none", "no blocker", "n/a")):
        r.blocker = None
    if "confirm" in r.current_step.lower() and r.blocker is None:
        r.ready_to_submit = True
    if not r.compensation_method:
        r.compensation_method = next(
            (f.split("(", 1)[-1].rstrip(")") for f in r.fields_filled if f.lower().startswith("compensation")), None
        )
    return r
