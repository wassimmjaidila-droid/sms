from flask import Flask, request, session, redirect, render_template_string
import sqlite3
import random
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "cle_secrete_w9eap_sms_app")
app.permanent_session_lifetime = 60 * 60 * 24 * 365
APP_PASSWORD = "W9EAP"
DB_NAME = "sms_app.db"

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (phone TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS contacts (owner TEXT, contact_phone TEXT, name TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, members TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, receiver TEXT, content TEXT, is_group INTEGER DEFAULT 0, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
    c.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY AUTOINCREMENT, caller TEXT, callee TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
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
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Connexion</title></head>
<body style="font-family:monospace; background:#eee; color:#000; padding:10px;">
<h2>Bonjour, écris le mot de passe</h2>
{% if error %}<p style="color:red;">{{ error }}</p>{% endif %}
<form method="POST" action="/login">
    Mot de passe : <input type="password" name="password" required><br><br>
    Numéro de téléphone (laisser vide pour générer au hasard) : <br>
    <input type="text" name="phone" id="phone" placeholder="06XXXXXXXX">
    <button type="button" onclick="document.getElementById('phone').value='{{ random_num }}'">Générer au hasard</button><br><br>
    <input type="submit" value="Entrer">
</form>
</body>
</html>
"""

HOME_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Messagerie - {{ me }}</title></head>
<body style="font-family:monospace; background:#fff; color:#000; padding:10px;">
<h3>Mon numéro : {{ me }} | <a href="/logout">Changer de compte</a></h3>
<hr>
<h4>1. Ajouter un contact</h4>
<form method="POST" action="/add_contact">
    Numéro : <input type="text" name="contact_phone" required size="12">
    Nom : <input type="text" name="name" required size="12">
    <button type="submit">Ajouter</button>
</form>
<h4>2. Mes contacts</h4>
<ul>
{% for c in contacts %}
    <li><b>{{ c.name }}</b> ({{ c.contact_phone }}) - <a href="/chat/{{ c.contact_phone }}">Discuter</a> | <a href="/call/{{ c.contact_phone }}">Appeler</a></li>
{% else %}
    <li>Aucun contact.</li>
{% endfor %}
</ul>
<h4>3. Créer un groupe</h4>
<form method="POST" action="/create_group">
    Nom du groupe : <input type="text" name="group_name" required size="15">
    Numéros : <input type="text" name="members" placeholder="0611...,0722..." size="20">
    <button type="submit">Créer</button>
</form>
<h4>4. Mes groupes</h4>
<ul>
{% for g in groups %}
    <li><b>{{ g.name }}</b> ({{ g.members }}) - <a href="/group/{{ g.id }}">Ouvrir discussion</a></li>
{% else %}
    <li>Aucun groupe.</li>
{% endfor %}
</ul>
<h4>5. Historique d'appels (simulés)</h4>
<ul>
{% for call in calls %}
    <li>{{ call.timestamp }} : <b>{{ call.caller }}</b> a appelé <b>{{ call.callee }}</b></li>
{% else %}
    <li>Aucun appel.</li>
{% endfor %}
</ul>
</body>
</html>
"""

CHAT_HTML = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Chat</title></head>
<body style="font-family:monospace; background:#fff; color:#000; padding:10px;">
<a href="/">← Retour</a>
<h3>Discussion : {{ target_name }}</h3>
<hr>
<div style="border:1px solid #000; padding:5px; max-height:300px; overflow-y:scroll; background:#f9f9f9;">
{% for m in messages %}
    <p style="margin:3px 0;"><b>{{ m.sender }}</b> [{{ m.timestamp }}] : {{ m.content }}</p>
{% else %}
    <p>Aucun message.</p>
{% endfor %}
</div>
<br>
<form method="POST">
    <input type="text" name="content" required style="width:70%;" autofocus placeholder="Message...">
    <button type="submit">Envoyer</button>
</form>
</body>
</html>
"""

@app.route("/")
def index():
    if not session.get("trusted") or not session.get("phone"):
        return render_template_string(LOGIN_HTML, error=None, random_num=generate_fr_number())
    me = session["phone"]
    conn = get_db()
    contacts = conn.execute("SELECT * FROM contacts WHERE owner=?", (me,)).fetchall()
    all_groups = conn.execute("SELECT * FROM groups").fetchall()
    my_groups = [g for g in all_groups if me in g["members"].split(",")]
    calls = conn.execute("SELECT * FROM calls WHERE caller=? OR callee=? ORDER BY id DESC LIMIT 15", (me, me)).fetchall()
    conn.close()
    return render_template_string(HOME_HTML, me=me, contacts=contacts, groups=my_groups, calls=calls)

@app.route("/login", methods=["POST"])
def login():
    pwd = request.form.get("password", "").strip()
    phone = request.form.get("phone", "").strip()
    if pwd != APP_PASSWORD:
        return render_template_string(LOGIN_HTML, error="Mot de passe incorrect.", random_num=generate_fr_number())
    if not phone:
        phone = generate_fr_number()
    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO users (phone) VALUES (?)", (phone,))
    conn.commit()
    conn.close()
    session.permanent = True
    session["trusted"] = True
    session["phone"] = phone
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
    return f"<body style='font-family:monospace;padding:10px;'><h2>Appel en cours vers {target}...</h2><a href='/'>Retour</a></body>"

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
