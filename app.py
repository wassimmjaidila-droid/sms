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
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Messagerie - {{ me }}</title>""" + BASE_STYLE + """</head>
<body>
<div class="topbar">
  <span>
    {% if has_avatar %}<img src="/avatar/{{ me }}" class="avatar" alt="">{% endif %}
    <b>{{ display_name }}</b> ({{ me }})
  </span>
  <label for="nav-toggle" class="burger-btn">☰</label>
  <input type="checkbox" id="nav-toggle">
  <div class="drawer">
    <a href="/">Accueil</a>
    <a href="#contacts">Contacts</a>
    <a href="#groups">Groupes</a>
    <a href="#calls">Appels</a>
    <a href="/logout">Changer de compte</a>
  </div>
</div>
<div class="wrap">
  <div class="box" id="contacts">
    <h4>Ajouter un contact</h4>
    <form method="POST" action="/add_contact">
      <input type="text" name="contact_phone" required size="12" placeholder="Identifiant / Numéro">
      <input type="text" name="name" required size="12" placeholder="Nom">
      <button type="submit">Ajouter</button>
    </form>
    <h4>Contacts</h4>
    <ul>
    {% for c in contacts %}
      <li><b>{{ c.name }}</b> ({{ c.contact_phone }}) - <a href="/chat/{{ c.contact_phone }}">Discuter</a> | <a href="/call/{{ c.contact_phone }}">Appeler</a></li>
    {% else %}
      <li>Aucun contact.</li>
    {% endfor %}
    </ul>
  </div>
  <div class="box" id="groups">
    <h4>Créer un groupe</h4>
    <form method="POST" action="/create_group">
      <input type="text" name="group_name" required size="15" placeholder="Nom">
      <input type="text" name="members" placeholder="0611...,0722..." size="20">
      <button type="submit">Créer</button>
    </form>
    <h4>Groupes</h4>
    <ul>
    {% for g in groups %}
      <li><b>{{ g.name }}</b> ({{ g.members }}) - <a href="/group/{{ g.id }}">Ouvrir</a></li>
    {% else %}
      <li>Aucun groupe.</li>
    {% endfor %}
    </ul>
  </div>
  <div class="box" id="calls">
    <h4>Appels</h4>
    <ul>
    {% for call in calls %}
      <li>{{ call.timestamp }} : <b>{{ call.caller }}</b> → <b>{{ call.callee }}</b></li>
    {% else %}
      <li>Aucun appel.</li>
    {% endfor %}
    </ul>
  </div>
</div>
</body>
</html>
"""

CHAT_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Chat</title>""" + BASE_STYLE + """</head>
<body>
<div class="topbar">
  <span>{{ target_name }}</span>
  <label for="nav-toggle" class="burger-btn">☰</label>
  <input type="checkbox" id="nav-toggle">
  <div class="drawer">
    <a href="/">Retour accueil</a>
    <a href="/logout">Changer de compte</a>
  </div>
</div>
<div class="wrap">
  <div class="box">
    <div class="msgs">
    {% for m in messages %}
      <p style="margin:3px 0;"><b>{{ m.sender }}</b> [{{ m.timestamp }}] : {{ m.content }}</p>
    {% else %}
      <p>Aucun message.</p>
    {% endfor %}
    </div>
    <form method="POST">
      <input type="text" name="content" required style="width:72%;" autofocus placeholder="Message...">
      <button type="submit">Envoyer</button>
    </form>
  </div>
</div>
</body>
</html>
"""

@app.route("/")
def index():
    if not session.get("trusted") or not session.get("phone"):
        return render_template_string(LOGIN_HTML, error=None, identifier_val="")
    me = session["phone"]
    conn = get_db()
    user = conn.execute("SELECT phone, name, avatar_b64 FROM users WHERE phone=?", (me,)).fetchone()
    contacts = conn.execute("SELECT * FROM contacts WHERE owner=?", (me,)).fetchall()
    all_groups = conn.execute("SELECT * FROM groups").fetchall()
    my_groups = [g for g in all_groups if me in g["members"].split(",")]
    calls = conn.execute("SELECT * FROM calls WHERE caller=? OR callee=? ORDER BY id DESC LIMIT 15", (me, me)).fetchall()
    conn.close()
    display_name = (user["name"] if user and user["name"] else me)
    has_avatar = bool(user and user["avatar_b64"])
    return render_template_string(HOME_HTML, me=me, display_name=display_name, has_avatar=has_avatar, contacts=contacts, groups=my_groups, calls=calls)

@app.route("/avatar/<phone>")
def avatar(phone):
    conn = get_db()
    user = conn.execute("SELECT avatar_mime, avatar_b64 FROM users WHERE phone=?", (phone,)).fetchone()
    conn.close()
    if not user or not user["avatar_b64"]:
        return "", 404
    raw = base64.b64decode(user["avatar_b64"])
    return Response(raw, mimetype=user["avatar_mime"] or "image/jpeg")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template_string(REGISTER_HTML, error=None)

    code = request.form.get("code", "").strip()
    name = request.form.get("name", "").strip() or None
    if code != APP_PASSWORD:
        return render_template_string(REGISTER_HTML, error="Code incorrect.")

    avatar_mime = None
    avatar_b64 = None
    file = request.files.get("avatar")
    if file and file.filename:
        data = file.read(MAX_AVATAR_BYTES + 1)
        if len(data) > MAX_AVATAR_BYTES:
            return render_template_string(REGISTER_HTML, error="Image trop lourde (max 1,5 Mo).")
        avatar_mime = file.mimetype if (file.mimetype and file.mimetype.startswith("image/")) else "image/jpeg"
        avatar_b64 = base64.b64encode(data).decode("ascii")

    conn = get_db()
    phone = generate_fr_number()
    while conn.execute("SELECT 1 FROM users WHERE phone=?", (phone,)).fetchone():
        phone = generate_fr_number()
    conn.execute(
        "INSERT INTO users (phone, name, avatar_mime, avatar_b64) VALUES (?, ?, ?, ?)",
        (phone, name, avatar_mime, avatar_b64),
    )
    conn.commit()
    conn.close()

    session.permanent = True
    session["trusted"] = True
    session["phone"] = phone
    return redirect("/")

@app.route("/login", methods=["POST"])
def login():
    identifier = request.form.get("identifier", "").strip()
    conn = get_db()
    user = conn.execute("SELECT phone FROM users WHERE phone=?", (identifier,)).fetchone()
    conn.close()
    if not user:
        return render_template_string(LOGIN_HTML, error="Identifiant introuvable.", identifier_val=identifier)
    session.permanent = True
    session["trusted"] = True
    session["phone"] = identifier
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/add_contact", methods=["POST"])
def add_contact():
    if not session.get("trusted"):
        return redirect("/")
    me = session["phone"]
    contact_phone = request.form.get("contact_phone", "").strip()
    name = request.form.get("name", "").strip()
    if contact_phone and name:
        conn = get_db()
        conn.execute("INSERT INTO contacts (owner, contact_phone, name) VALUES (?, ?, ?)", (me, contact_phone, name))
        conn.commit()
        conn.close()
    return redirect("/")

@app.route("/create_group", methods=["POST"])
def create_group():
    if not session.get("trusted"):
        return redirect("/")
    me = session["phone"]
    gname = request.form.get("group_name", "").strip()
    members_raw = request.form.get("members", "").strip()
    members_list = [m.strip() for m in members_raw.split(",") if m.strip()]
    if me not in members_list:
        members_list.append(me)
    if gname:
        conn = get_db()
        conn.execute("INSERT INTO groups (name, members) VALUES (?, ?)", (gname, ",".join(members_list)))
        conn.commit()
        conn.close()
    return redirect("/")

@app.route("/call/<target>")
def call_contact(target):
    if not session.get("trusted"):
        return redirect("/")
    me = session["phone"]
    conn = get_db()
    conn.execute("INSERT INTO calls (caller, callee) VALUES (?, ?)", (me, target))
    conn.commit()
    conn.close()
    return f"<!DOCTYPE html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'>{BASE_STYLE}</head><body><div class='wrap'><div class='box'><h2>Appel en cours vers {target}...</h2><a href='/'>Retour</a></div></div></body></html>"

@app.route("/chat/<target>", methods=["GET", "POST"])
def chat(target):
    if not session.get("trusted"):
        return redirect("/")
    me = session["phone"]
    conn = get_db()
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if content:
            conn.execute("INSERT INTO messages (sender, receiver, content, is_group) VALUES (?, ?, ?, 0)", (me, target, content))
            conn.commit()
    messages = conn.execute(
        "SELECT * FROM messages WHERE is_group=0 AND ((sender=? AND receiver=?) OR (sender=? AND receiver=?)) ORDER BY id ASC",
        (me, target, target, me)
    ).fetchall()
    conn.close()
    return render_template_string(CHAT_HTML, target_name=target, messages=messages)

@app.route("/group/<int:group_id>", methods=["GET", "POST"])
def group_chat(group_id):
    if not session.get("trusted"):
        return redirect("/")
    me = session["phone"]
    conn = get_db()
    grp = conn.execute("SELECT * FROM groups WHERE id=?", (group_id,)).fetchone()
    if not grp:
        conn.close()
        return redirect("/")
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if content:
            conn.execute("INSERT INTO messages (sender, receiver, content, is_group) VALUES (?, ?, ?, 1)", (me, str(group_id), content))
            conn.commit()
    messages = conn.execute(
        "SELECT * FROM messages WHERE is_group=1 AND receiver=? ORDER BY id ASC",
        (str(group_id),)
    ).fetchall()
    conn.close()
    return render_template_string(CHAT_HTML, target_name=grp["name"], messages=messages)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
