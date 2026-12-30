from flask import Flask, request, session, redirect, render_template_string, Response
import sqlite3
import random
import base64
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cle_secrete_w9eap_sms_app")
app.permanent_session_lifetime = 60 * 60 * 24 * 365
APP_PASSWORD = "W9EAP"
DB_NAME = "sms_app.db"
MAX_AVATAR_BYTES = 1_500_000

BASE_STYLE = """
<style>
  body { margin:0; font-family:monospace; background:#1e5aa8; color:#fff; }
  .topbar { display:flex; align-items:center; justify-content:space-between; background:#123b73; padding:10px 12px; border-bottom:1px solid #0b264a; position:relative; }
  .burger-btn { font-size:20px; cursor:pointer; user-select:none; padding:2px 8px; border:1px solid #6fa3e6; }
  #nav-toggle { display:none; }
  .drawer { display:none; position:absolute; top:100%; left:0; right:0; background:#123b73; border-bottom:1px solid #0b264a; padding:10px 12px; z-index:10; }
  #nav-toggle:checked + .drawer { display:block; }
  .drawer a { display:block; color:#fff; padding:6px 0; text-decoration:none; }
  .wrap { padding:12px; max-width:720px; margin:auto; }
  .box { background:#17498a; border:1px solid #6fa3e6; padding:10px; margin-bottom:12px; }
  a { color:#cfe4ff; }
  input, button { font-family:monospace; padding:5px; margin:3px 0; }
  .msgs { background:#0f315e; border:1px solid #6fa3e6; padding:8px; max-height:300px; overflow-y:auto; }
  .avatar { width:36px; height:36px; object-fit:cover; border:1px solid #cfe4ff; vertical-align:middle; }
</style>
"""

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (phone TEXT PRIMARY KEY, name TEXT, avatar_mime TEXT, avatar_b64 TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS contacts (owner TEXT, contact_phone TEXT, name TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, members TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, receiver TEXT, content TEXT, is_group INTEGER DEFAULT 0, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
    c.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY AUTOINCREMENT, caller TEXT, callee TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
    cols = [r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()]
    for col in ("name", "avatar_mime", "avatar_b64"):
        if col not in cols:
            c.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT")
    conn.commit()
    conn.close()

init_db()

def generate_fr_number():
    prefix = random.choice(["06", "07"])
    rest = "".join([str(random.randint(0, 9)) for _ in range(8)])
    return f"{prefix}{rest}"

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Connexion</title>""" + BASE_STYLE + """</head>
<body>
<div class="topbar">
  <span>SMS</span>
  <label for="nav-toggle" class="burger-btn">☰</label>
  <input type="checkbox" id="nav-toggle">
  <div class="drawer">
    <a href="/">Connexion</a>
    <a href="/register">Créer un nouveau compte</a>
  </div>
</div>
<div class="wrap">
  <div class="box">
    <h2>Connexion</h2>
    {% if error %}<p style="color:#ffb3b3;">{{ error }}</p>{% endif %}
    <form method="POST" action="/login">
      Identifiant : <input type="text" name="identifier" value="{{ identifier_val }}" required placeholder="06XXXXXXXX"><br>
      <button type="submit">Entrer</button>
    </form>
    <hr>
    <form method="GET" action="/register">
      <button type="submit">Créer un nouveau compte</button>
    </form>
  </div>
</div>
</body>
</html>
"""

REGISTER_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Nouveau compte</title>""" + BASE_STYLE + """</head>
<body>
<div class="topbar">
  <span>Nouveau compte</span>
  <label for="nav-toggle" class="burger-btn">☰</label>
  <input type="checkbox" id="nav-toggle">
  <div class="drawer"><a href="/">Retour connexion</a></div>
</div>
<div class="wrap">
  <div class="box">
    <h2>Créer un nouveau compte</h2>
    {% if error %}<p style="color:#ffb3b3;">{{ error }}</p>{% endif %}
    <form method="POST" action="/register" enctype="multipart/form-data">
      Code : <input type="password" name="code" required><br>
      Nom (optionnel) : <input type="text" name="name" placeholder="Ton nom"><br>
      Photo de profil (optionnel) : <input type="file" name="avatar" accept="image/*"><br>
      <button type="submit">Créer le compte</button>
    </form>
    <p><a href="/">Déjà un compte ? Se connecter</a></p>
  </div>
</div>
</body>
</html>
"""

HOME_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1
