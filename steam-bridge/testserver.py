"""
testserver.py – Lokaler Testserver fuer LEGALE Automatisierungs-Tests.
Bildet das Steam-Formular nach. Kein CAPTCHA, keine echten Accounts.
Start: python testserver.py  ->  http://localhost:8000/register
"""
from flask import Flask, request
from markupsafe import escape

app = Flask(__name__)

FORM = """
<!doctype html><html lang="de"><head><meta charset="utf-8">
<title>Test-Registrierung</title></head><body>
<h1>Test-Registrierung</h1>
<form method="post" action="/register">
  <p><label>E-Mail <input id="email" name="email"></label></p>
  <p><label>E-Mail erneut <input id="reenter_email" name="reenter_email"></label></p>
  <p><label>Land <select id="country" name="country">
    <option value="DE">DE</option><option value="AT">AT</option>
    <option value="CH">CH</option></select></label></p>
  <p><label>Tag <input id="birthday_day" name="birthday_day"></label>
     <label>Monat <input id="birthday_month" name="birthday_month"></label>
     <label>Jahr <input id="birthday_year" name="birthday_year"></label></p>
  <p><label><input type="checkbox" id="i_agree_check" name="agree">
     Ich stimme den Bedingungen zu</label></p>
  <p><button id="createAccountButton" type="submit">Weiter</button></p>
</form>
</body></html>
"""

STEP2 = """
<!doctype html><html lang="de"><head><meta charset="utf-8">
<title>Test-Registrierung – Schritt 2</title></head><body>
<h1>Schritt 2: Account-Name und Passwort</h1>
<form method="post" action="/done">
  <input type="hidden" name="email" value="{email}">
  <p><label>Account-Name <input id="accountname" name="accountname"></label></p>
  <p><label>Passwort <input type="password" id="password" name="password"></label></p>
  <p><label>Passwort erneut <input type="password" id="reenter_password"
     name="reenter_password"></label></p>
  <p><button id="createAccountButton" type="submit">Fertig</button></p>
</form>
</body></html>
"""

DONE = """
<!doctype html><html lang="de"><head><meta charset="utf-8">
<title>Fertig</title></head><body>
<div id="post_captcha_area">
  <h1>Test-Account angelegt</h1>
  <p>E-Mail: {email}</p>
  <p>Diese Registrierung war ein lokaler Test – kein echter Steam-Account.</p>
</div>
</body></html>
"""

@app.get("/register")
def register_form():
    return FORM

@app.post("/register")
def register_submit():
    return STEP2.format(email=escape(request.form.get("email", "?")))

@app.post("/done")
def done():
    return DONE.format(email=escape(request.form.get("email", "?")))

if __name__ == "__main__":
    print("Testserver: http://localhost:8000/register")
    app.run(host="127.0.0.1", port=8000, debug=False)
