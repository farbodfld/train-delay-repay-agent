# Train-Delay Repay agent 🚆💷

**Your train was late. DelayBack notices, tells you, and fills in the Delay Repay claim for you. You only check it and press Submit.**

Built at the H Company Computer Use Agents Hackathon, London, 28 Nov 2026.

## Demo video
[![DelayBack demo video](https://img.youtube.com/vi/AWagMK8XDeg/maxresdefault.jpg)](https://youtu.be/AWagMK8XDeg)

## The problem
UK rail passengers are owed money every time a train is 15+ minutes late (Delay Repay), but most never claim:
- you have to notice the delay yourself and remember to claim within 28 days;
- every train company has its own claim portal, with a 5-step form, dropdowns, address lookups and ticket uploads;
- there is no API, so nothing can claim for you. Only a human, or a computer-use agent, can fill these forms.

## The solution
DelayBack is **voice first**: you press one button and talk to it (ElevenLabs). If you prefer, you can type to the same
assistant or tap Yes / No. Behind the scenes it uses H computer-use agents for everything else.

1. **Spot it first.** An H agent checks the user's saved commute on Realtime Trains and reads the scheduled vs actual
   arrival (structured output).
2. **Tell the user.** The page (and an ElevenLabs voice agent) says: *"Your 08:02 from Colchester arrived 34 minutes
   late. You're owed about £21.25. Shall I fill in the claim for you?"*
3. **Fill the form.** On "yes", an H computer-use agent opens the real Greater Anglia Delay Repay portal in H's cloud
   browser, pulls the passenger and journey data from our backend through **custom tools**, uploads the e-ticket
   screenshot, and fills every step.
4. **Hand over, never submit.** The agent stops on the final Confirm page. The user watches it live (Agent View),
   checks the form, solves the captcha and presses Submit. DelayBack never submits a claim.
5. **Remember.** Profile, journeys and every claim event are kept in memory (Cognee), so the user never types the
   same details twice and can ask "what have I claimed this month?".

## How we use the sponsors' tools
| Tool | Where | What it does |
|---|---|---|
| **H Agents API** (`hai-agents`) | `agents/` | `h/web-surfer-flash` agents: delay detection (`answer_schema` → `DelayCheck`), form filling (`answer_schema` → `ClaimFormResult`), `start_session` + `agent_view_url` for the live view, `idle_timeout_s` so the filled form stays open for the user, `session_files.write_file` to give the agent the e-ticket image, `send_message` to steer. |
| **H custom tools** | `backend/tools.py` | `get_user_profile()` and `get_journey(journey_id)`: the agent asks our backend for data instead of getting a giant prompt. |
| **ElevenLabs** | `frontend/index.html`, `infra/setup_elevenlabs_agent.py` | The main interface. A Conversational Agent (voice, or text-only chat with the same agent via `@elevenlabs/client`) drives the whole flow with client tools: `check_delay`, `approve_claim`, `decline_claim`, `get_status`, `open_filled_form`, `get_claim_history`. When the form is ready, the app sends the agent an update and it tells the user. `setup_elevenlabs_agent.py` configures the prompt, first message and tools through the API. |
| **Cognee** | `memory/cognee_memory.py` | Knowledge-graph memory of profile, journeys and claim events; `/ask` answers questions about past claims. |
| **AWS** | `Dockerfile`, `infra/DEPLOY_AWS.md` | Docker image on ECR, served by AWS App Runner (eu-west-2). |

## Architecture
```mermaid
flowchart LR
  U[User<br/>web page + voice] -->|Check now / yes| API[FastAPI backend<br/>AWS App Runner]
  API -->|start_session + answer_schema| HD[H agent: delay check<br/>Realtime Trains]
  API -->|start_session + custom tools| HF[H agent: claim form<br/>Greater Anglia portal]
  HF -->|get_user_profile / get_journey| API
  API --> MEM[(JSON store + Cognee)]
  U <-->|ElevenLabs Conversational Agent<br/>approve_claim / decline_claim| API
  HF -->|agent_view_url| U
  U -->|checks form, solves captcha,<br/>presses Submit| GA[Greater Anglia]
```

## Safety rules (enforced in prompts and code)
- The agent **never** clicks Submit, in any mode. `/approve` only hands the filled form to the user.
- The agent never types bank or card numbers and never tries to solve captchas.
- Only fake demo data is in the repo (`demo/seed_user.json`, a sample e-ticket marked "NOT VALID").
- `DEMO_MODE=true` (default) takes the delay from `demo/delay.json`, so the demo works even on a day when trains run on time.

## Run locally
```bash
cp .env.example .env      # put your HAI_API_KEY in it
./run.sh                  # http://localhost:8000
./run.sh spike            # just the form-filling agent, prints the live Agent View link
./run.sh detect           # just the delay check
```
Without `HAI_API_KEY` the form filling is simulated, so the page still works end to end.

Feature flags (`.env`): `DEMO_MODE`, `USE_CUSTOM_TOOLS`, `USE_COGNEE` (+ `pip install -r requirements-memory.txt`,
`LLM_API_KEY`), `USE_ELEVENLABS` (+ `ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID`).

## Deploy
See [`infra/DEPLOY_AWS.md`](infra/DEPLOY_AWS.md) (Docker → ECR → App Runner).

## What we learned about the form
No login; 5 steps; postcode lookup; the e-ticket "Unique Ticket Reference" must be 2 letters + 9 characters;
a ticket image is required; reCAPTCHA sits only on the last page next to Submit, which is exactly where the
human takes over.


