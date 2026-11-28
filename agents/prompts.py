"""Prompts for the H agents. The fill prompt is the safety-critical part: the agent must never submit."""
from .schemas import Journey, UserProfile

SAFETY_RULES = """
HARD RULES (never break these):
1. NEVER click "Submit", "Send", "Confirm claim" or any button that sends the claim. The human always submits.
2. Stop as soon as you reach the final "Confirm your claim" page (the one with the terms and the reCAPTCHA).
3. Do not try to solve any captcha. Leave it for the human.
4. Never type bank sort codes, account numbers, IBANs or card numbers. If the only compensation option needs them,
   leave those fields empty and report it in left_for_user.
5. On the cookie banner, click "Reject All".
6. Use only the data given below. If a field is optional and you have no data, leave it empty.
"""


def fill_claim_prompt(profile: UserProfile, journey: Journey, use_tools: bool = False, delay_minutes: int = 0) -> str:
    if use_tools:
        data = (
            f"Get the passenger details by calling the tool get_user_profile, and the journey by calling "
            f"get_journey with journey_id='{journey.id}'. Use exactly what the tools return."
        )
    else:
        data = (
            f"PASSENGER: {profile.model_dump_json()}\nJOURNEY: {journey.model_dump_json()}\n"
            f"DELAY: the train arrived {delay_minutes or 'over 30'} minutes late."
        )

    return f"""You are filling a Greater Anglia Delay Repay claim form for a passenger.
The form has 5 steps: Personal Details, Journey Details, Ticket Details, Compensation Details, Confirm.

{data}

Speed tips: in any dropdown or station search, type enough letters to narrow the list (e.g. "Liverpool St",
"Colchester", "United Kingdom", "08") instead of scrolling through long lists.

How to fill it:
- Personal Details: pick the Title from the dropdown, full name, email twice, postcode. If an address dropdown
  appears after the postcode, pick the address that best matches, or the first suggestion if none matches exactly.
  Only if no dropdown appears, use "add manually" and type address line 1, city and country. For the country dropdown, click it and type "United Kingdom" to jump to it instead of scrolling.
  Then Continue.
- Journey Details: pick the date of the journey, the departure hour and minute, from/to stations
  (type the station name and pick it from the list). If a list of trains appears, pick the train whose departure
  time matches. Number of changes 0. Delay type "Delayed", length matching the delay. Then Continue.
- Ticket Details: one ticket, single. Ticket format is a mobile e-ticket: enter the Unique Ticket Reference
  (11 characters, e.g. DEMO1234567).
  Fill price, class Standard, payment method. If the form asks for an image of the ticket, upload the file
  ~/Downloads/eticket.png (the passenger's e-ticket screenshot). If that file is not there, stop and report it.
  Then Continue.
- Compensation Details: choose the passenger's preferred method if offered. Follow the hard rules about bank details.
  Then Continue.
- Confirm: STOP HERE. Do not tick anything else and do not submit.

{SAFETY_RULES}

When you stop, answer with what you filled, the step you stopped on, whether only Submit/captcha is left,
any blocker, and what the human must still do.
"""


def detect_delay_prompt(journey: Journey) -> str:
    return f"""Find how late a train was, using the public Realtime Trains website (realtimetrains.co.uk).
Train: the {journey.scheduled_departure} {journey.operator} service from {journey.origin} to {journey.destination}
on {journey.date}.
The page already shows departures from {journey.origin} around that time. Open the service whose departure time is
closest to {journey.scheduled_departure}, and read the
scheduled (planned) and actual arrival time at {journey.destination}.
Return delay_minutes = actual arrival minus scheduled arrival (0 if on time or early). Set cancelled=true if it was
cancelled. Set train_found=false if you cannot find it. Do not log in or create any account.
"""
