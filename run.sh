#!/usr/bin/env bash
# Usage: ./run.sh            -> install deps (first time) and start the app on http://localhost:8000
#        ./run.sh spike      -> run the form-filling spike (needs HAI_API_KEY in .env)
#        ./run.sh detect     -> run the delay check
set -euo pipefail
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
case "${1:-app}" in
  spike)  python -m agents.spike_fill_claim ;;
  detect) python -m agents.detect_delay ;;
  *)      uvicorn backend.main:app --reload --port "${PORT:-8000}" ;;
esac
