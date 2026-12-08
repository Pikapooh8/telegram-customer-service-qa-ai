import os, sqlite3, time, hashlib, hmac
from pathlib import Path
from contextlib import contextmanager
DB = os.getenv("DATABASE", "data/analytics.db")
RETENTION = int(os.getenv("RETENTION_DAYS", "30"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS groups(id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS consent(g INTEGER, u INTEGER, PRIMARY KEY(g,u));
CREATE TABLE IF NOT EXISTS messages(g INTEGER, m INTEGER, u INTEGER, ts INTEGER, reply INTEGER, tone TEXT, PRIMARY KEY(g,m));
CREATE INDEX IF NOT EXISTS msg_time ON messages(g,ts);
"""
@contextmanager
def connect():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(DB, timeout=15)
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        with c: yield c
    finally: c.close()

def prune(c, now=None):
    c.execute("DELETE FROM messages WHERE ts < ?", ((now or int(time.time()))-max(1,RETENTION)*86400,))

def enable(g, enabled):
    with connect() as c:
        c.execute("INSERT INTO groups VALUES (?,?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled",(g,int(enabled)))
        if not enabled:
            c.execute("DELETE FROM messages WHERE g=?",(g,))
            c.execute("DELETE FROM consent WHERE g=?",(g,))
            tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "cases3" in tables:
                c.execute("DELETE FROM qa3 WHERE case_id IN (SELECT id FROM cases3 WHERE g=?)",(g,))
                for table in ("drafts3","evaluation3","kb3","audit3","cases3"):
                    c.execute("DELETE FROM "+table+" WHERE g=?",(g,))

def consent(g,u,on):
    with connect() as c:
        if on:
            if not c.execute("SELECT 1 FROM groups WHERE id=? AND enabled=1",(g,)).fetchone(): return False
            c.execute("INSERT OR IGNORE INTO consent VALUES (?,?)",(g,u))
        else:
            c.execute("DELETE FROM consent WHERE g=? AND u=?",(g,u))
            c.execute("DELETE FROM messages WHERE g=? AND u=?",(g,u))
        return True

def permitted(g,u):
    with connect() as c:
        return bool(c.execute("SELECT 1 FROM consent JOIN groups ON groups.id=consent.g WHERE g=? AND u=? AND enabled=1",(g,u)).fetchone())

def record(g,m,u,ts,reply,tone):
    with connect() as c:
        prune(c)
        c.execute("""INSERT OR IGNORE INTO messages SELECT ?,?,?,?,?,? WHERE EXISTS
          (SELECT 1 FROM consent JOIN groups ON groups.id=consent.g WHERE g=? AND u=? AND enabled=1)""",(g,m,u,ts,reply,tone,g,u))

def label(g,u):
    key=os.getenv("DASHBOARD_PASSWORD","demo-only").encode()
    return "Member "+hmac.new(key,f"{g}:{u}".encode(),hashlib.sha256).hexdigest()[:10]

def fetch(g):
    with connect() as c:
        prune(c)
        return c.execute("""SELECT a.u,a.ts,a.tone,b.u,
          CASE WHEN b.u IS NOT NULL AND a.u != b.u AND a.ts>=b.ts THEN a.ts-b.ts END
          FROM messages a LEFT JOIN messages b ON a.g=b.g AND a.reply=b.m
          WHERE a.g=? ORDER BY a.ts""",(g,)).fetchall()
