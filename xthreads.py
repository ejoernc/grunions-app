"""Board-to-board threads across clubs (D-083). They live in the platform database (regulars.db), not in one club's
file: the thread, which clubs are in it, and its messages. In each club the thread is the chat channel xb:<id>,
readable by the people in that club's board chat (Manage › Club › Threads), and only once the club has joined.

Status per club: invited → joined (its board accepted) · declined · left. The club that started it is joined."""
import datetime as _dt
import json

STATUS_WORDS = {"joined": "Joined", "invited": "Invited · waiting for their board", "declined": "Declined", "left": "Left",
                "requested": "Asked to join"}


def ensure(d):
    d.executescript("""
    CREATE TABLE IF NOT EXISTS xthreads(id INTEGER PRIMARY KEY, title TEXT NOT NULL, about TEXT NOT NULL DEFAULT '',
        owner TEXT NOT NULL, created_at TEXT, deleted INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS xthread_groups(thread_id INTEGER NOT NULL, group_slug TEXT NOT NULL, status TEXT NOT NULL,
        invited_by TEXT, at TEXT, PRIMARY KEY(thread_id, group_slug));
    CREATE TABLE IF NOT EXISTS xthread_messages(id INTEGER PRIMARY KEY, thread_id INTEGER NOT NULL, group_slug TEXT NOT NULL,
        member_id INTEGER NOT NULL, who TEXT NOT NULL, initials TEXT NOT NULL DEFAULT '', body TEXT NOT NULL, at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS xthread_reads(thread_id INTEGER NOT NULL, group_slug TEXT NOT NULL, member_id INTEGER NOT NULL,
        last_read INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(thread_id, group_slug, member_id));
    """)
    if "public" not in [r[1] for r in d.execute("PRAGMA table_info(xthreads)")]:
        d.execute("ALTER TABLE xthreads ADD COLUMN public INTEGER NOT NULL DEFAULT 0")  # D-095: a public network is listed


def _now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def key(tid):
    return "xb:%d" % tid


def tid_of(ch):
    try:
        return int(ch.split(":", 1)[1])
    except (IndexError, ValueError):
        return 0


def get(d, tid):
    return d.execute("SELECT * FROM xthreads WHERE id=? AND deleted=0", (tid,)).fetchone()


def status(d, tid, slug):
    row = d.execute("SELECT status FROM xthread_groups WHERE thread_id=? AND group_slug=?", (tid, slug)).fetchone()
    return row[0] if row else ""


def clubs(d, tid):
    """[(group row, status)] for every club asked, the starting club first."""
    t = get(d, tid)
    rows = d.execute("""SELECT g.*, x.status AS xstatus FROM xthread_groups x JOIN groups g ON g.slug=x.group_slug
        WHERE x.thread_id=? ORDER BY (g.slug=?) DESC, g.name""", (tid, t["owner"] if t else "")).fetchall()
    return rows


def for_group(d, slug, statuses=("joined", "invited")):
    """Threads a club is in or invited to."""
    q = ",".join("?" * len(statuses))
    return d.execute("""SELECT t.*, x.status AS xstatus FROM xthreads t JOIN xthread_groups x ON x.thread_id=t.id
        WHERE t.deleted=0 AND x.group_slug=? AND x.status IN (%s) ORDER BY t.title""" % q, (slug,) + tuple(statuses)).fetchall()


def create(d, title, about, owner, public=False):
    title = " ".join((title or "").split())[:40]
    if len(title) < 2:
        raise ValueError("Name the network.")
    tid = d.execute("INSERT INTO xthreads(title, about, owner, created_at, public) VALUES(?,?,?,?,?)",
                    (title, " ".join((about or "").split())[:80], owner, _now(), 1 if public else 0)).lastrowid
    d.execute("INSERT INTO xthread_groups VALUES(?,?,?,?,?)", (tid, owner, "joined", owner, _now()))
    return tid


def update(d, tid, title, about):
    title = " ".join((title or "").split())[:40]
    if len(title) < 2:
        raise ValueError("Name the network.")
    d.execute("UPDATE xthreads SET title=?, about=? WHERE id=?", (title, " ".join((about or "").split())[:80], tid))


def set_public(d, tid, public):
    d.execute("UPDATE xthreads SET public=? WHERE id=?", (1 if public else 0, tid))


# ---- D-095: every club in a network is equal. Any joined club can invite and approve; each club can only leave. ----
def ask_to_join(d, tid, slug):
    t = get(d, tid)
    if not t or not t["public"]:
        raise ValueError("That network isn't taking requests.")
    if status(d, tid, slug) in ("joined", "invited", "requested"):
        raise ValueError("Your club already has a place in it.")
    d.execute("""INSERT INTO xthread_groups VALUES(?,?,?,?,?) ON CONFLICT(thread_id, group_slug)
        DO UPDATE SET status='requested', invited_by=excluded.invited_by, at=excluded.at""", (tid, slug, "requested", slug, _now()))


def answer_request(d, tid, slug, approve):
    if status(d, tid, slug) != "requested":
        raise ValueError("There's no request to answer.")
    d.execute("UPDATE xthread_groups SET status=?, at=? WHERE thread_id=? AND group_slug=?",
              ("joined" if approve else "declined", _now(), tid, slug))


def public_for_group(d, slug):
    """Public networks a club is in (its team page links to them)."""
    return d.execute("""SELECT t.*, (SELECT COUNT(*) FROM xthread_groups y WHERE y.thread_id=t.id AND y.status='joined') AS n
        FROM xthreads t JOIN xthread_groups x ON x.thread_id=t.id
        WHERE t.deleted=0 AND t.public=1 AND x.group_slug=? AND x.status='joined' ORDER BY t.title""", (slug,)).fetchall()


def invite(d, tid, slug, by):
    if not d.execute("SELECT 1 FROM groups WHERE slug=?", (slug,)).fetchone():
        raise ValueError("There's no club like that.")
    now = status(d, tid, slug)
    if now == "joined":
        raise ValueError("That club is already in it.")
    d.execute("""INSERT INTO xthread_groups VALUES(?,?,?,?,?) ON CONFLICT(thread_id, group_slug)
        DO UPDATE SET status='invited', invited_by=excluded.invited_by, at=excluded.at""", (tid, slug, "invited", by, _now()))


def answer(d, tid, slug, accept):
    if status(d, tid, slug) != "invited":
        raise ValueError("There's no invite to answer.")
    d.execute("UPDATE xthread_groups SET status=?, at=? WHERE thread_id=? AND group_slug=?",
              ("joined" if accept else "declined", _now(), tid, slug))


def leave(d, tid, slug):
    d.execute("UPDATE xthread_groups SET status='left', at=? WHERE thread_id=? AND group_slug=?", (_now(), tid, slug))


def delete(d, tid, slug):
    t = get(d, tid)
    if not t or t["owner"] != slug:
        raise ValueError("Only the club that started it can delete it.")
    d.execute("UPDATE xthreads SET deleted=1 WHERE id=?", (tid,))


def post(d, tid, slug, member, who, initials, body):
    return d.execute("INSERT INTO xthread_messages(thread_id, group_slug, member_id, who, initials, body, at) VALUES(?,?,?,?,?,?,?)",
                     (tid, slug, member, who, initials, body, _now())).lastrowid


def messages(d, tid, after=0, before=0, limit=80):
    if before:
        rows = d.execute("SELECT * FROM xthread_messages WHERE thread_id=? AND id<? ORDER BY id DESC LIMIT ?", (tid, before, limit)).fetchall()
    else:
        rows = d.execute("SELECT * FROM xthread_messages WHERE thread_id=? AND id>? ORDER BY id DESC LIMIT ?", (tid, after, limit)).fetchall()
    return list(reversed(rows))


def latest(d, tid):
    return d.execute("SELECT * FROM xthread_messages WHERE thread_id=? ORDER BY id DESC LIMIT 1", (tid,)).fetchone()


def mark_read(d, tid, slug, member):
    last = latest(d, tid)
    d.execute("""INSERT INTO xthread_reads VALUES(?,?,?,?) ON CONFLICT(thread_id, group_slug, member_id)
        DO UPDATE SET last_read=excluded.last_read""", (tid, slug, member, last["id"] if last else 0))


def unread(d, tid, slug, member):
    row = d.execute("SELECT last_read FROM xthread_reads WHERE thread_id=? AND group_slug=? AND member_id=?", (tid, slug, member)).fetchone()
    return d.execute("""SELECT COUNT(*) FROM xthread_messages WHERE thread_id=? AND id>? AND NOT (group_slug=? AND member_id=?)""",
                     (tid, row[0] if row else 0, slug, member)).fetchone()[0]
