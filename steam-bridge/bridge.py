"""
bridge.py – Lokaler Formular-Filler fuer das AgentMail-Tool.
Startet ein SICHTBARES Chromium, fuellt Steam-Formularfelder,
stoppt vor CAPTCHA und vor 'Fertig'. Mensch bleibt im Loop.

Start:  python bridge.py
Health: http://127.0.0.1:5055/health
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
from playwright.sync_api import sync_playwright
import os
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

# Zum Testen: BRIDGE_TARGET_URL=http://localhost:8000/register python bridge.py
STEAM_JOIN = os.environ.get("BRIDGE_TARGET_URL",
                            "https://store.steampowered.com/join/")


def ensure_page(url: str = STEAM_JOIN):
    global _browser, _page, _pw
    if _page and not _page.is_closed():
        return _page
    if not _pw:
        _pw = sync_playwright().start()
    _browser = _pw.chromium.launch(headless=False)
    _page = _browser.new_page()
    _page.goto(url)
    return _page


@app.get("/health")
def health():
    return jsonify(ok=True,
                   browser_open=bool(_page and not _page.is_closed()),
                   session={k: ("***" if k == "pass" and v else v)
                            for k, v in _session.items()})


@app.post("/open")
def open_page():
    with _lock:
        try:
            page = ensure_page(STEAM_JOIN)
            page.bring_to_front()
            return jsonify(ok=True, url=page.url)
        except Exception as e:
            return jsonify(error=str(e)), 500


@app.post("/fill")
def fill():
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip()
    country = (data.get("country") or "DE").strip()
    day = str(data.get("day") or "1")
    month = str(data.get("month") or "1")
    year = str(data.get("year") or "1990")
    if not email:
        return jsonify(error="email fehlt"), 400

    with _lock:
        try:
            page = ensure_page(STEAM_JOIN)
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
            return jsonify(ok=True,
                           msg="Formular gefuellt. Bitte CAPTCHA im Browser loesen "
                               "und 'Weiter' klicken. Danach 'Name/Passwort eintragen'.")
        except Exception as e:
            return jsonify(error=f"{type(e).__name__}: {e}"), 500


@app.post("/fill_credentials")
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
    print(" Health: http://127.0.0.1:5055/health")
    print(" Beenden: Strg+C")
    print("=" * 60)
    app.run(host="127.0.0.1", port=5055, debug=False)
