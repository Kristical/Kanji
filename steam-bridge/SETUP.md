# Setup in 3 Schritten

1. **Einmalig einrichten und starten:**
       ./start.sh
   (Windows: siehe unten)

2. **Pruefen:**
   - http://localhost:8000/register  -> Test-Formular
   - http://127.0.0.1:5055/health    -> {"ok":true}

3. **Tool "Adressen auf Knopfdruck" oeffnen**, Steam-Konto anlegen, Schritt 3:
   - Einmal den **Bridge-Code** eintragen. Er steht beim Start im Fenster von
     bridge.py. Fester Code: `BRIDGE_TOKEN=meincode python bridge.py`.
   - **"Alles automatisch eintragen"** (ein Knopf): Die Bridge fuellt das
     Formular aus. Du loest im Bridge-Fenster das Captcha, klickst Weiter und
     bestaetigst die Mail. Name und Passwort traegt die Bridge dann selbst ein,
     sobald die Felder erscheinen. Fertig klickst du.
   - "Name/Passwort erneut eintragen" ist der Notfallknopf, falls das
     automatische Eintragen nicht greift.

   Die Knoepfe oeffnen jeweils einen Tab auf `127.0.0.1:5055/go`. Die
   Artifact-Seite darf die Bridge nicht direkt aufrufen (Content-Security-Policy),
   ein normaler Link geht aber. Die Daten stehen hinter `#` und werden nie
   uebers Netz geschickt; die Seite loescht sie danach aus dem Verlauf.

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
- Fuellt Name/Passwort auf 2. Seite von selbst, sobald die Felder erscheinen
- **Klickt NIE auf Weiter/Fertig**
- **Loest KEIN CAPTCHA**
- Laeuft nur auf 127.0.0.1
- Jeder Aufruf braucht den Bridge-Code, sonst koennte jede Webseite die Bridge steuern

## Legal testen
Bridge gegen den Testserver statt gegen Steam starten:
    BRIDGE_TARGET_URL=http://localhost:8000/register python bridge.py
    (Windows: set BRIDGE_TARGET_URL=http://localhost:8000/register)
Optional zusaetzlich im HTML den Steam-Link auf dieselbe URL setzen.
Der Testserver hat beide Schritte (E-Mail-Formular -> Name/Passwort -> Fertig),
der komplette Flow laeuft also lokal – ohne Steam-ToS zu beruehren.
