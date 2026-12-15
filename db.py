"""Camada de banco: SQLite em 1 arquivo. Só 2 tabelas, serve para qualquer módulo."""
import json, os, sqlite3, time, uuid
from flask import g

PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "data", "diario.sqlite"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS records (
  id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, module TEXT NOT NULL, kind TEXT NOT NULL,
  date TEXT NOT NULL, data TEXT NOT NULL DEFAULT '{}', created REAL);
CREATE INDEX IF NOT EXISTS idx_rec ON records(profile_id, module, date);
"""

def conn():
    if "db" not in g:
        g.db = sqlite3.connect(PATH)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db

def close(_=None):
    d = g.pop("db", None)
    if d: d.close()

def _row(r):
    d = dict(r); d["data"] = json.loads(d["data"]); return d

def profiles():
    return [_row(r) for r in conn().execute("SELECT * FROM profiles ORDER BY name")]

def save_profile(pid, name, data):
    conn().execute("INSERT OR REPLACE INTO profiles VALUES (?,?,?)", (pid, name, json.dumps(data)))
    conn().commit()

def delete_profile(pid):
    conn().execute("DELETE FROM records WHERE profile_id=?", (pid,))
    conn().execute("DELETE FROM profiles WHERE id=?", (pid,))
    conn().commit()

def records(pid, module, date=None):
    q, a = "SELECT * FROM records WHERE profile_id=? AND module=?", [pid, module]
    if date: q += " AND date=?"; a.append(date)
    return [_row(r) for r in conn().execute(q + " ORDER BY date DESC, created DESC", a)]

def save_record(pid, module, kind, date, data, rid=None):
    rid = rid or f"rec_{uuid.uuid4().hex[:10]}"
    conn().execute("INSERT OR REPLACE INTO records VALUES (?,?,?,?,?,?,?)",
                   (rid, pid, module, kind, date, json.dumps(data), time.time()))
    conn().commit()

def delete_record(rid):
    conn().execute("DELETE FROM records WHERE id=?", (rid,)); conn().commit()

def clear_day(pid, module, date):
    conn().execute("DELETE FROM records WHERE profile_id=? AND module=? AND date=?", (pid, module, date))
    conn().commit()
