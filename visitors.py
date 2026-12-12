"""Regulars-wide accounts and visitor messages (D-093).

A Regulars account no longer needs a club: someone in no club keeps their profile here (accounts), confirmed by an
email link (account_tokens). Anyone with an account can message a club's thread that allows requests from its team
page: the message is a visitor request (vreqs, vmsgs) on the platform, never a member row in that club."""
import datetime as dt
import hashlib
import json
import secrets

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
  email TEXT PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL, preferred_first TEXT, phone TEXT,
  birth_date TEXT, gender_identity TEXT, gender_self TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS account_tokens(
  token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
  next_path TEXT, pending TEXT);
CREATE TABLE IF NOT EXISTS vreqs(
  id INTEGER PRIMARY KEY, slug TEXT NOT NULL, audience TEXT NOT NULL, email TEXT NOT NULL, name TEXT, subject TEXT,
  status TEXT NOT NULL DEFAULT 'open', created TEXT, updated TEXT, last_side TEXT NOT NULL DEFAULT 'visitor', picked_by TEXT);
CREATE TABLE IF NOT EXISTS vmsgs(
  id INTEGER PRIMARY KEY, vreq_id INTEGER NOT NULL, side TEXT NOT NULL, author TEXT, body TEXT NOT NULL, at TEXT);
CREATE TABLE IF NOT EXISTS vreads(
  vreq_id INTEGER NOT NULL, reader TEXT NOT NULL, last_id INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(vreq_id, reader));
"""

LINK_MINUTES = 30


def ensure(xp):
    xp.executescript(SCHEMA)


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def account(xp, email):
    ensure(xp)
    return xp.execute("SELECT * FROM accounts WHERE email=?", ((email or "").lower(),)).fetchone()


def new_token(xp, email, next_path="", pending=None):
    """A one-time sign-in link for an account (or one being made: pending holds the sign-up until it's confirmed)."""
    ensure(xp)
    tok = secrets.token_urlsafe(32)
    xp.execute("INSERT INTO account_tokens(token_hash, email, expires, used, next_path, pending) VALUES(?,?,?,0,?,?)",
               (hashlib.sha256(tok.encode()).hexdigest(), email.lower(),
                (dt.datetime.utcnow() + dt.timedelta(minutes=LINK_MINUTES)).isoformat(), next_path or None,
                json.dumps(pending) if pending else None))
    xp.commit()
    return tok


def use_token(xp, tok):
    """The account email the link signs in, or None. Makes the account on the first use of a sign-up link."""
    ensure(xp)
    h = hashlib.sha256((tok or "").encode()).hexdigest()
    r = xp.execute("SELECT * FROM account_tokens WHERE token_hash=?", (h,)).fetchone()
    if not r or r["used"] or r["expires"] < dt.datetime.utcnow().isoformat():
        return None, ""
    xp.execute("UPDATE account_tokens SET used=1 WHERE token_hash=?", (h,))
    if r["pending"] and not account(xp, r["email"]):
        p = json.loads(r["pending"])
        xp.execute("""INSERT INTO accounts(email, first, last, preferred_first, phone, birth_date, gender_identity, gender_self)
            VALUES(?,?,?,?,?,?,?,?)""", (r["email"], p.get("first", ""), p.get("last", ""), p.get("preferred_first") or None,
                                         p.get("phone") or None, p.get("birth_date") or None, p.get("gender_identity") or None,
                                         p.get("gender_self") or None))
    xp.commit()
    return r["email"], r["next_path"] or ""


def create(xp, slug, audience, email, name, subject, body):
    ensure(xp)
    now = _now()
    rid = xp.execute("""INSERT INTO vreqs(slug, audience, email, name, subject, status, created, updated, last_side)
        VALUES(?,?,?,?,?, 'open', ?, ?, 'visitor')""", (slug, audience, email.lower(), name, subject, now, now)).lastrowid
    xp.execute("INSERT INTO vmsgs(vreq_id, side, author, body, at) VALUES(?, 'visitor', ?, ?, ?)", (rid, name, body, now))
    xp.commit()
    return rid


def get(xp, rid):
    ensure(xp)
    return xp.execute("SELECT * FROM vreqs WHERE id=?", (rid,)).fetchone()


def messages(xp, rid):
    return xp.execute("SELECT * FROM vmsgs WHERE vreq_id=? ORDER BY id", (rid,)).fetchall()


def reply(xp, rid, side, author, body):
    now = _now()
    xp.execute("INSERT INTO vmsgs(vreq_id, side, author, body, at) VALUES(?,?,?,?,?)", (rid, side, author, body, now))
    sets = "updated=?, last_side=?, status='open'"
    args = [now, side]
    if side == "club":
        sets += ", picked_by=COALESCE(picked_by, ?)"
        args.append(author)
    xp.execute("UPDATE vreqs SET %s WHERE id=?" % sets, args + [rid])
    xp.commit()


def resolve(xp, rid):
    xp.execute("UPDATE vreqs SET status='resolved', updated=? WHERE id=?", (_now(), rid))
    xp.commit()


def for_email(xp, email):
    ensure(xp)
    return xp.execute("SELECT * FROM vreqs WHERE email=? ORDER BY updated DESC", ((email or "").lower(),)).fetchall()


def for_group(xp, slug):
    ensure(xp)
    return xp.execute("SELECT * FROM vreqs WHERE slug=? ORDER BY updated DESC", (slug,)).fetchall()


# ---- Unread (D-093): reader = "e:<email>" for the visitor, "m:<group>:<member id>" for someone in the club ----
def visitor_reader(email):
    return "e:" + (email or "").lower()


def club_reader(slug, mid):
    return "m:%s:%d" % (slug, mid)


def mark_read(xp, rid, reader):
    ensure(xp)
    last = xp.execute("SELECT COALESCE(MAX(id),0) FROM vmsgs WHERE vreq_id=?", (rid,)).fetchone()[0]
    xp.execute("""INSERT INTO vreads(vreq_id, reader, last_id) VALUES(?,?,?)
        ON CONFLICT(vreq_id, reader) DO UPDATE SET last_id=excluded.last_id""", (rid, reader, last))
    xp.commit()


def unread(xp, rid, reader, side):
    """Messages from the other side since this reader last opened the thread."""
    ensure(xp)
    row = xp.execute("SELECT last_id FROM vreads WHERE vreq_id=? AND reader=?", (rid, reader)).fetchone()
    return xp.execute("SELECT COUNT(*) FROM vmsgs WHERE vreq_id=? AND side!=? AND id>?", (rid, side, row[0] if row else 0)).fetchone()[0]


def last_message(xp, rid):
    return xp.execute("SELECT * FROM vmsgs WHERE vreq_id=? ORDER BY id DESC LIMIT 1", (rid,)).fetchone()
