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
    c.
