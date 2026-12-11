"""Board-to-board threads across clubs (D-083). They live in the platform database (regulars.db), not in one club's
file: the thread, which clubs are in it, and its messages. In each club the thread is the chat channel xb:<id>,
readable by the people in that club's board chat (Manage › Club › Threads), and only once the club has joined.

Status per club: invited → joined (its board accepted) · declined · left. The club that started it is joined."""
import datetime as _dt
import json

STATUS_WORDS = {"joined": "Joined", "invited": "Invited · waiting for their board", "declined": "Declined", "left": "Left"}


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


def create(d, title, about, owner):
    title = " ".join((title or "").split())[:40]
    if len(title) < 2:
        raise ValueError("Name the thread.")
    tid = d.execute("INSERT INTO xthreads(title, about, owner, created_at) VALUES(?,?,?,?)",
                    (title, " ".join((about or "").split())[:80], owner, _now())).lastrowid
    d.execute("INSERT INTO xthread_groups VALUES(?,?,?,?,?)", (tid, owner, "joined", owner, _now()))
    return tid


def update(d, tid, title, about):
    title = " ".join((title or "").split())[:40]
    if len(title) < 2:
        raise ValueError("Name the thread.")
    d.execute("UPDATE xthreads SET title=?, about=? WHERE id=?", (title, " ".join((about or "").split())[:80], tid))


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
    t = get(d, tid)
    if t and t["owner"] == slug:
        raise ValueError("You started this thread. Delete it instead.")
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
