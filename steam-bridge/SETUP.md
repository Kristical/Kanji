# Setup in 3 Schritten

1. **Einmalig einrichten und starten:**
       ./start.sh
   (Windows: siehe unten)

2. **Pruefen:**
   - http://localhost:8000/register  -> Test-Formular
   - http://127.0.0.1:5055/health    -> {"ok":true}

3. **HTML-Tool oeffnen** ("Adressen auf Knopfdruck.html")
   und die zwei neuen Buttons im Steam-View nutzen.

## Windows
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    playwright install chromium
    python testserver.py    # Terminal 1
    python bridge.py        # Terminal 2

## Was der Filler macht
- Oeffnet SICHTBARES Chromium
- Fuellt E-Mail/Land/Geburtsdatum/Haekchen
- Fuellt Name/Passwort auf 2. Seite (mit Paste-Trick)
- **Klickt NIE auf Weiter/Fertig**
- **Loest KEIN CAPTCHA**
- Laeuft nur auf 127.0.0.1

## Legal testen
Bridge gegen den Testserver statt gegen Steam starten:
    BRIDGE_TARGET_URL=http://localhost:8000/register python bridge.py
    (Windows: set BRIDGE_TARGET_URL=http://localhost:8000/register)
Optional zusaetzlich im HTML den Steam-Link auf dieselbe URL setzen.
Der Testserver hat beide Schritte (E-Mail-Formular -> Name/Passwort -> Fertig),
der komplette Flow laeuft also lokal – ohne Steam-ToS zu beruehren.
