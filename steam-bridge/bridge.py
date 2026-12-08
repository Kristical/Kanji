"""
bridge.py – Lokaler Formular-Filler fuer das AgentMail-Tool.
Startet ein SICHTBARES Chromium, fuellt Steam-Formularfelder,
stoppt vor CAPTCHA und vor 'Fertig'. Mensch bleibt im Loop.

Start:  python bridge.py
Health: http://127.0.0.1:5055/health

Die Artifact-Seite auf claude.ai darf 127.0.0.1 nicht per fetch erreichen
(Content-Security-Policy). Sie oeffnet stattdessen Links auf /go#... in einem
neuen Tab; diese Seite (gleicher Ursprung wie die Bridge) ruft dann /fill bzw.
/fill_credentials auf. Alles hinter '#' geht nie ueber das Netz.

Jeder Aufruf braucht den Bridge-Code (Header X-Bridge-Token), den die Bridge
beim Start anzeigt. So kann keine fremde Webseite die Bridge fernsteuern.
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
from playwright.sync_api import sync_playwright
from functools import wraps
import hmac
import json
import os
import secrets
import threading

app = Flask(__name__)
# flask-cors behandelt diese Strings als Regex mit Praefix-Match –
# daher explizit verankern, sonst passt z.B. "http://localhost.evil.com".
CORS(app, origins=[r"^http://localhost(:\d+)?$",
                   r"^http://127\.0\.0\.1(:\d+)?$",
                   r"^https://([a-z0-9-]+\.)*claude\.ai$"])

_lock = threading.Lock()
_pw = None
_browser = None
_page = None
_session = {"email": "", "user": "", "pass": ""}

# Fester Code per Umgebungsvariable, sonst bei jedem Start ein neuer.
TOKEN = os.environ.get("BRIDGE_TOKEN") or secrets.token_hex(4)


def need_token(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        got = request.headers.get("X-Bridge-Token", "")
        if not hmac.compare_digest(got.encode(), TOKEN.encode()):
            return jsonify(error="Bridge-Code fehlt oder ist falsch. "
                                 "Den Code zeigt das Bridge-Fenster beim Start."), 403
        return fn(*a, **kw)
    return wrapper

# Zum Testen: BRIDGE_TARGET_URL=http://localhost:8000/register python bridge.py
STEAM_JOIN = os.environ.get("BRIDGE_TARGET_URL",
                            "https://store.steampowered.com/join/")


# Laeuft im Steam-Fenster bei jedem Seitenaufbau. Wartet, bis die Felder fuer
# Account-Name und Passwort sichtbar sind (bei Steam erst nach der Mail-
# Bestaetigung, in derselben Seite), und traegt sie dann EINMAL ein.
# Klickt nichts an. "Fertig" bleibt beim Menschen.
AUTO_CREDS_JS = """
(() => {
  const C = %s;
  if (location.origin !== C.origin) return;
  const setVal = (el, v) => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
    for (const t of ['input', 'change', 'keyup', 'blur'])
      el.dispatchEvent(new Event(t, {bubbles: true}));
  };
  const find = (sels) => sels.map((s) => document.querySelector(s))
                             .find((el) => el && el.offsetParent !== null);
  const iv = setInterval(() => {
    const u = find(["input[name='accountname']", "input[name='username']", "#account_name", "#accountname"]);
    const p1 = find(["input[name='password']", "#password"]);
    const p2 = find(["input[name='reenter_password']", "#reenter_password"]);
    if (!u || !p1) return;
    clearInterval(iv);
    if (!u.value) setVal(u, C.user);
    if (!p1.value) setVal(p1, C.pass);
    if (p2 && !p2.value) setVal(p2, C.pass);
  }, 700);
})();
"""


def _origin(url: str) -> str:
    from urllib.parse import urlsplit
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}"


def ensure_page(url: str = STEAM_JOIN, creds=None):
    """Gibt das offene Fenster zurueck. Mit creds: frisches Fenster, das Name
    und Passwort selbst eintraegt, sobald die zweite Seite erscheint."""
    global _browser, _page, _pw
    if _page and not _page.is_closed() and not creds:
        return _page
    if not _pw:
        _pw = sync_playwright().start()
    if not _browser or not _browser.is_connected():
        _browser = _pw.chromium.launch(headless=False)
    if _page and not _page.is_closed():
        _page.context.close()  # altes Skript mit alten Daten verwerfen
    ctx = _browser.new_context()
    if creds:
        ctx.add_init_script(AUTO_CREDS_JS % json.dumps(
            {"origin": _origin(url), "user": creds["user"], "pass": creds["pass"]}))
    _page = ctx.new_page()
    _page.goto(url)
    return _page


@app.get("/health")
def health():
    return jsonify(ok=True,
                   browser_open=bool(_page and not _page.is_closed()),
                   session={k: ("***" if k == "pass" and v else v)
                            for k, v in _session.items()})


GO_PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Steam-Bridge</title>
<style>body{font:17px/1.5 system-ui,sans-serif;max-width:34em;margin:12vh auto;padding:0 20px}
#m.err{color:#c62828}#m.ok{color:#1b7f4b}</style></head><body>
<h1>Steam-Bridge</h1><p id="m">Arbeite &hellip;</p>
<script>
async function run() {
  const m = document.getElementById('m');
  if (location.hash.length < 2) return;
  m.textContent = 'Arbeite \u2026'; m.className = '';
  const q = new URLSearchParams(location.hash.slice(1));
  history.replaceState(null, '', location.pathname);  // Daten aus dem Verlauf nehmen
  const act = q.get('a'), tok = q.get('t') || '';
  const body = act === 'creds' ? {user: q.get('user'), pass: q.get('pass')}
             : act === 'all' ? {email: q.get('email'), user: q.get('user'), pass: q.get('pass')}
             : {email: q.get('email')};
  const url = act === 'creds' ? '/fill_credentials' : (act === 'fill' || act === 'all') ? '/fill' : '';
  if (!url) { m.textContent = 'Unbekannte Aktion.'; m.className = 'err'; return; }
  try {
    const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Bridge-Token': tok}, body: JSON.stringify(body)});
    const j = await r.json();
    m.textContent = (j.msg || j.error || 'Unbekannte Antwort.') + (j.ok ? ' Diesen Tab kannst du schliessen.' : '');
    m.className = j.ok ? 'ok' : 'err';
  } catch (e) { m.textContent = 'Bridge nicht erreichbar: ' + e; m.className = 'err'; }
}
run();
window.addEventListener('hashchange', run);  // zweiter Klick im selben Tab
</script></body></html>"""


@app.get("/go")
def go():
    resp = app.response_class(GO_PAGE, mimetype="text/html")
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/open")
@need_token
def open_page():
    with _lock:
        try:
            page = ensure_page(STEAM_JOIN)
            page.bring_to_front()
            return jsonify(ok=True, url=page.url)
        except Exception as e:
            return jsonify(error=str(e)), 500


@app.post("/fill")
@need_token
def fill():
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip()
    country = (data.get("country") or "DE").strip()
    day = str(data.get("day") or "1")
    month = str(data.get("month") or "1")
    year = str(data.get("year") or "1990")
    user = (data.get("user") or "").strip()
    pw = data.get("pass") or ""
    if not email:
        return jsonify(error="email fehlt"), 400
    creds = {"user": user, "pass": pw} if user and pw else None

    with _lock:
        try:
            page = ensure_page(STEAM_JOIN, creds)
            page.bring_to_front()
            page.wait_for_selector("#email", timeout=15000)
            page.fill("#email", email)
            page.fill("#reenter_email", email)
            try:
                page.select_option("#country", country)
            except Exception:
                pass
            for sel, val in (("#birthday_day", day),
                             ("#birthday_month", month),
                             ("#birthday_year", year)):
                try:
                    page.fill(sel, val)
                except Exception:
                    pass
            try:
                page.check("#i_agree_check")
            except Exception:
                pass
            _session["email"] = email
            if creds:
                _session["user"], _session["pass"] = user, pw
                return jsonify(ok=True, auto=True,
                               msg="Formular gefuellt. Jetzt im Bridge-Fenster CAPTCHA "
                                   "loesen und 'Weiter' klicken, dann die Mail bestaetigen. "
                                   "Name und Passwort traegt die Bridge danach selbst ein. "
                                   "'Fertig' klickst du.")
            return jsonify(ok=True,
                           msg="Formular gefuellt. Bitte CAPTCHA im Browser loesen "
                               "und 'Weiter' klicken. Danach 'Name/Passwort eintragen'.")
        except Exception as e:
            return jsonify(error=f"{type(e).__name__}: {e}"), 500


@app.post("/fill_credentials")
@need_token
def fill_credentials():
    data = request.get_json(force=True, silent=True) or {}
    user = (data.get("user") or "").strip()
    pw = data.get("pass") or ""
    if not user or not pw:
        return jsonify(error="user oder pass fehlt"), 400

    with _lock:
        try:
            page = _page
            if not page or page.is_closed():
                return jsonify(error="Kein offenes Browserfenster. Erst /fill."), 400
            page.bring_to_front()
            candidates_user = ["input[name='accountname']",
                               "input[name='username']", "#account_name"]
            candidates_pw = ["input[name='password']", "#password"]
            candidates_pw2 = ["input[name='reenter_password']",
                              "#reenter_password"]
            filled = False
            for sel in candidates_user:
                if page.locator(sel).count():
                    page.fill(sel, user); filled = True; break
            if not filled:
                return jsonify(error="Account-Name-Feld nicht gefunden."), 500
            for sel in candidates_pw:
                if page.locator(sel).count():
                    page.fill(sel, pw); break
            for sel in candidates_pw2:
                if page.locator(sel).count():
                    page.fill(sel, pw); break
            for sel in candidates_pw[:1] + candidates_pw2[:1]:
                try:
                    if page.locator(sel).count():
                        page.click(sel); page.keyboard.press("End")
                        page.keyboard.type("x"); page.keyboard.press("Backspace")
                except Exception:
                    pass
            _session["user"] = user
            _session["pass"] = pw
            return jsonify(ok=True,
                           msg="Name/Passwort eingetragen. Bitte bei Steam "
                               "'Fertig' klicken.")
        except Exception as e:
            return jsonify(error=f"{type(e).__name__}: {e}"), 500


@app.post("/close")
@need_token
def close():
    global _browser, _page, _pw
    with _lock:
        try:
            if _page and not _page.is_closed():
                _page.close()
            if _browser:
                _browser.close()
            if _pw:
                _pw.stop()
        except Exception:
            pass
        _browser = _page = _pw = None
        _session.update({"email": "", "user": "", "pass": ""})
        return jsonify(ok=True)


if __name__ == "__main__":
    print("=" * 60)
    print(" bridge.py laeuft auf http://127.0.0.1:5055")
    print(f" Ziel:   {STEAM_JOIN}")
    print(f" Bridge-Code (einmal im Tool eintragen): {TOKEN}")
    print(" Health: http://127.0.0.1:5055/health")
    print(" Beenden: Strg+C")
    print("=" * 60)
    # threaded=False: Playwrights sync-API funktioniert nur in dem Thread,
    # der sie gestartet hat. Mit Threads scheitert jeder zweite Aufruf.
    app.run(host="127.0.0.1", port=5055, debug=False, threaded=False)
