"""Put the passenger's e-ticket screenshot into the cloud browser's ~/Downloads so the agent can upload it."""
import base64
import time
from typing import Optional

from agents import config
from agents.schemas import Journey

REMOTE_TICKET_PATH = "~/Downloads/eticket.png"


def upload_ticket_image(client, session_id: str, journey: Journey, wait_s: int = 90) -> Optional[str]:
    if not journey.ticket_image:
        return None
    content = base64.b64encode((config.DEMO_DIR / journey.ticket_image).read_bytes()).decode()
    deadline = time.time() + wait_s
    last_err = None
    while time.time() < deadline:  # the browser machine may still be starting
        try:
            resp = client.session_files.write_file(session_id, path=REMOTE_TICKET_PATH, content_base64=content)
            return getattr(resp, "path", REMOTE_TICKET_PATH)
        except Exception as err:
            last_err = err
            time.sleep(5)
    print(f"Could not upload the ticket image: {last_err}")
    return None
