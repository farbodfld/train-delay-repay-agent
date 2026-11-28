"""H custom tools: the agent calls these during the session to pull data from our backend
(instead of us pasting everything into a giant prompt). The SDK runs them in our process while we wait."""
from memory.store import store


def get_user_profile() -> dict:
    """Return the passenger's contact details (title, full name, email, postcode, address, city, country)
    and preferred compensation method, to fill the Delay Repay claim form."""
    return store.get_profile()



def get_journey(journey_id: str) -> dict:
    """Return one saved journey by id: operator, origin, destination, date (YYYY-MM-DD), scheduled departure and
    arrival, delay minutes, ticket type, ticket format, unique ticket reference, ticket price in GBP, payment method."""
    journey = store.get_journey(journey_id)
    if journey is None:
        raise ValueError(f"No journey with id {journey_id}")
    return journey


CLAIM_TOOLS = [get_user_profile, get_journey]
