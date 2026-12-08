#!/usr/bin/env bash
set -e
if [ ! -d ".venv" ]; then
  echo ">> Lege virtuelle Umgebung an..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
echo ">> Installiere Abhaengigkeiten..."
pip install -q -r requirements.txt
echo ">> Installiere Chromium fuer Playwright..."
playwright install chromium
echo ""
echo ">> Starte Testserver  (Terminal 1, http://localhost:8000/register)"
python testserver.py &
TS=$!
echo ">> Testserver PID: $TS"
echo ""
echo ">> Starte bridge.py (Terminal 2, http://127.0.0.1:5055/health)"
echo ">> Beenden mit Strg+C (stoppt auch den Testserver)"
trap "kill $TS 2>/dev/null || true" EXIT
python bridge.py
