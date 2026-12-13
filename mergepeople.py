"""Merge duplicate people (D-119). Moves everything the other account did onto the kept person, keeps one name,
email and photo, retires the other sign-in, and can be undone for 30 days.

Everything moves by introspection: every table column that names a person (PERSON_COLUMNS), and direct-message
channels (dm:a:b) that include the other account. A row that can't move because the kept person already has the
same one (one Going per event, say) stays with the retired account; nothing is deleted. Each move is recorded so
Undo puts it back.
"""
import datetime as dt
import json

PERSON_COLUMNS = ("member_id", "by_id", "other_id", "created_by", "assignee_id", "verified_by", "host_id",
                  "driver_id", "rider_id", "decided_by", "requested_by")
SKIP_TABLES = {"members", "merge_requests", "merge_undos", "merge_dismissed", "banned_contacts", "login_tokens",
               "scope_reviews", "sqlite_sequence"}
PROFILE = ("first", "last", "preferred_first", "email", "phone", "photo")
UNDO_DAYS = 30


def ensure(d):
    d.execute("""CREATE TABLE IF NOT EXISTS merge_requests(id INTEGER PRIMARY KEY, kept_id INTEGER, other_id INTEGER, at TEXT, status TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS merge_undos(id INTEGER PRIMARY KEY, kept_id INTEGER, other_id INTEGER, snapshot TEXT, until TEXT, undone INTEGER DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS merge_dismissed(a INTEGER NOT NULL, b INTEGER NOT NULL, at TEXT NOT NULL DEFAULT '', PRIMARY KEY(a, b))""")


def _digits(phone):
    return "".join(ch for ch in str(phone or "") if ch.isdigit())[-10:]


def _pair(a, b):
    return (a, b) if a < b else (b, a)


def candidates(d):
    """Possible duplicates: two people on the team with the same phone (only when exactly two share it), the same
    email, or the same name and birth date. Pairs marked "Not the same" are left out. Returns [{"keep": row, "other": row, "why": "same phone"}],
    keeping the older account."""
    ensure(d)
    people = d.execute("""SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1
        AND COALESCE(team_status,'') IN ('', 'inactive') ORDER BY id""").fetchall()
    dismissed = {(r["a"], r["b"]) for r in d.execute("SELECT a, b FROM merge_dismissed")}
    found = {}
    def add(x, y, why):
        key = _pair(x["id"], y["id"])
        if key in dismissed: return
        found.setdefault(key, set()).add(why)
    shared = {}
    for m in people:
        if len(_digits(m["phone"])) >= 7: shared[_digits(m["phone"])] = shared.get(_digits(m["phone"]), 0) + 1
    by = {}
    for m in people:
        keys = []
        if len(_digits(m["phone"])) >= 7 and shared[_digits(m["phone"])] == 2:  # 3+ sharing a phone: a placeholder or a family, not a duplicate
            keys.append(("phone", _digits(m["phone"])))
        if (m["email"] or "").strip(): keys.append(("email", m["email"].strip().lower()))
        bd = (m["birth_date"] if "birth_date" in m.keys() else "") or ""
        if bd and (m["last"] or "").strip():
            keys.append(("name", "%s|%s|%s" % ((m["first"] or "").strip().lower(), m["last"].strip().lower(), bd)))
        for k in keys:
            for other in by.get(k, []):
                add(other, m, {"phone": "same phone", "email": "same email", "name": "same name and birthday"}[k[0]])
            by.setdefault(k, []).append(m)
    rows = {m["id"]: m for m in people}
    return [{"keep": rows[a], "other": rows[b], "why": " · ".join(sorted(w))} for (a, b), w in sorted(found.items())]


def duplicate_of(d, mid):
    for c in candidates(d):
        if mid in (c["keep"]["id"], c["other"]["id"]):
            return c
    return None


def dismiss(d, a, b):
    ensure(d)
    x, y = _pair(int(a), int(b))
    d.execute("INSERT OR IGNORE INTO merge_dismissed(a, b, at) VALUES(?,?,?)", (x, y, dt.date.today().isoformat()))


def _tables(d):
    out = []
    for (t,) in d.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        if t in SKIP_TABLES or t.startswith("sqlite_"): continue
        cols = [r[1] for r in d.execute("PRAGMA table_info(%s)" % t)]
        out.append((t, [c for c in cols if c in PERSON_COLUMNS], "channel" in cols))
    return out


def moves(d, other):
    """What merging moves, for the sheet: Going answers, check-ins, payments, chats."""
    def one(sql, *args):
        try: return d.execute(sql, args).fetchone()[0] or 0
        except Exception: return 0
    return {"going": one("SELECT COUNT(*) FROM rsvps WHERE member_id=? AND going=1", other)
                     + one("SELECT COUNT(*) FROM lineup_rsvps WHERE member_id=? AND going=1", other),
            "checkins": one("SELECT COUNT(*) FROM checkins WHERE member_id=?", other),
            "payments": one("SELECT COUNT(*) FROM charges WHERE member_id=? AND status!='void'", other)
                        + one("SELECT COUNT(*) FROM payment_records WHERE member_id=?", other),
            "records": one("SELECT COUNT(*) FROM external_memberships WHERE member_id=?", other)
                       + one("SELECT COUNT(*) FROM waiver_acceptances WHERE member_id=?", other),
            "chats": one("SELECT COUNT(DISTINCT channel) FROM messages WHERE member_id=?", other)}


def _dm_rename(channel, other, kept):
    try:
        _, a, b = channel.split(":")
        a, b = int(a), int(b)
    except ValueError:
        return None
    if other not in (a, b): return None
    rest = b if a == other else a
    if rest == kept: return None  # their chat with each other stays with the retired account
    lo, hi = sorted((kept, rest))
    return "dm:%d:%d" % (lo, hi)


def merge(d, kept_id, other_id, keep_name="kept", keep_email="kept", keep_photo="kept", today=None):
    """Move everything from other_id onto kept_id. keep_* = kept | other picks whose name, email and photo stay.
    Returns the undo id."""
    ensure(d)
    kept = d.execute("SELECT * FROM members WHERE id=?", (kept_id,)).fetchone()
    other = d.execute("SELECT * FROM members WHERE id=?", (other_id,)).fetchone()
    if not kept or not other or kept_id == other_id:
        raise ValueError("Pick two different people.")
    today = today or dt.date.today()
    changed = []
    for t, cols, has_channel in _tables(d):
        for c in cols:
            ids = [r[0] for r in d.execute("SELECT rowid FROM %s WHERE %s=?" % (t, c), (other_id,))]
            for rid in ids:
                d.execute("UPDATE OR IGNORE %s SET %s=? WHERE rowid=?" % (t, c), (kept_id, rid))
                if d.execute("SELECT %s FROM %s WHERE rowid=?" % (c, t), (rid,)).fetchone()[0] == kept_id:
                    changed.append([t, rid, c, other_id])
        if has_channel:
            for rid, ch in d.execute("SELECT rowid, channel FROM %s WHERE channel LIKE 'dm:%%'" % t).fetchall():
                new = _dm_rename(ch or "", other_id, kept_id)
                if not new: continue
                d.execute("UPDATE OR IGNORE %s SET channel=? WHERE rowid=?" % t, (new, rid))
                if d.execute("SELECT channel FROM %s WHERE rowid=?" % t, (rid,)).fetchone()[0] == new:
                    changed.append([t, rid, "channel", ch])
    snap = {"kept": {k: kept[k] for k in PROFILE if k in kept.keys()},
            "other": {k: other[k] for k in PROFILE + ("joined", "team_status", "status_since") if k in other.keys()},
            "changed": changed}
    taken_email = other["email"]
    d.execute("UPDATE members SET email=?, joined=0, team_status='merged', status_since=? WHERE id=?",
              ("merged-%d@retired.regulars.invalid" % other_id, today.isoformat(), other_id))
    if keep_name == "other":
        d.execute("UPDATE members SET first=?, last=?, preferred_first=? WHERE id=?", (other["first"], other["last"], other["preferred_first"], kept_id))
    if keep_email == "other" and taken_email:
        d.execute("UPDATE members SET email=? WHERE id=?", (taken_email, kept_id))
    if keep_photo == "other" and other["photo"]:
        d.execute("UPDATE members SET photo=? WHERE id=?", (other["photo"], kept_id))
    if not (kept["phone"] or "").strip() and (other["phone"] or "").strip():
        d.execute("UPDATE members SET phone=? WHERE id=?", (other["phone"], kept_id))
    until = (today + dt.timedelta(days=UNDO_DAYS)).isoformat()
    return d.execute("INSERT INTO merge_undos(kept_id, other_id, snapshot, until) VALUES(?,?,?,?)",
                     (kept_id, other_id, json.dumps(snap, default=str), until)).lastrowid


def undo(d, undo_id, today=None):
    """Put every moved row back and restore both profiles. False when it's past the 30 days or already undone."""
    ensure(d)
    row = d.execute("SELECT * FROM merge_undos WHERE id=? AND COALESCE(undone,0)=0", (undo_id,)).fetchone()
    today = (today or dt.date.today()).isoformat()
    if not row or (row["until"] or "") < today:
        return False
    snap = json.loads(row["snapshot"])
    for t, rid, col, old in reversed(snap.get("changed") or []):
        try:
            d.execute("UPDATE OR IGNORE %s SET %s=? WHERE rowid=?" % (t, col), (old, rid))
        except Exception:
            pass
    k, o = snap.get("kept") or {}, snap.get("other") or {}
    if k:
        d.execute("UPDATE members SET %s WHERE id=?" % ", ".join("%s=?" % c for c in k), (*k.values(), row["kept_id"]))
    if o:
        d.execute("UPDATE members SET %s WHERE id=?" % ", ".join("%s=?" % c for c in o), (*o.values(), row["other_id"]))
    d.execute("UPDATE merge_undos SET undone=1 WHERE id=?", (undo_id,))
    return True
