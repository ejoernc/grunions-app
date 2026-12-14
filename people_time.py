"""People over time (D-116): one club setting. Inactive = no Going and no check-in for `inactive_days`; inactive people
stay in their chats and lists but don't count in Needs attention or the People stats (they have their own, Inactive).
Removed = inactive for `remove_days` more: off every chat and roster until they rejoin. Staff (admins, active coaches,
the board) are never marked. Removal is off (0) until the club sets it, so turning this on never surprises anyone."""
import datetime as dt

DEFAULT_INACTIVE_DAYS = 120
INACTIVE_CHOICES = (60, 90, 120, 180, 365)
REMOVE_CHOICES = (0, 90, 180, 365)  # 0 = never


def ensure(d):
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    if "removed_at" not in cols:
        d.execute("ALTER TABLE members ADD COLUMN removed_at TEXT")  # additive; NULL = on the roster
    if "removed_why" not in cols:
        d.execute("ALTER TABLE members ADD COLUMN removed_why TEXT")  # additive; 'left' = they left themselves
    d.execute("CREATE TABLE IF NOT EXISTS club_meta(key TEXT PRIMARY KEY, value TEXT)")


def _meta(d, key, default):
    row = d.execute("SELECT value FROM club_meta WHERE key=?", (key,)).fetchone()
    try:
        return int(row[0]) if row and row[0] not in (None, "") else default
    except (TypeError, ValueError):
        return default


def settings(d):
    ensure(d)
    return {"inactive_days": _meta(d, "inactive_days", DEFAULT_INACTIVE_DAYS), "remove_days": _meta(d, "remove_days", 0)}


def save(d, inactive_days=None, remove_days=None):
    ensure(d)
    if inactive_days is not None:
        if int(inactive_days) not in INACTIVE_CHOICES: raise ValueError("Choose how long.")
        d.execute("INSERT OR REPLACE INTO club_meta(key, value) VALUES('inactive_days', ?)", (str(int(inactive_days)),))
    if remove_days is not None:
        if int(remove_days) not in REMOVE_CHOICES: raise ValueError("Choose how long.")
        d.execute("INSERT OR REPLACE INTO club_meta(key, value) VALUES('remove_days', ?)", (str(int(remove_days)),))


def _staff(m, cols):
    return bool(m["is_admin"] or (m["role"] or "") in ("coach", "system") or ("board_member" in cols and m["board_member"]))


def last_active(d):
    """member_id -> the last day they said Going to a practice or checked in (or joined, if neither)."""
    out = {}
    for mid, day in d.execute("SELECT id, substr(COALESCE(created,''),1,10) FROM members"):
        out[mid] = day or ""
    for mid, day in d.execute("SELECT r.member_id, MAX(p.date) FROM rsvps r JOIN practices p ON p.id=r.practice_id WHERE r.going=1 GROUP BY r.member_id"):
        if day and day > out.get(mid, ""): out[mid] = day
    for mid, day in d.execute("SELECT member_id, MAX(practice_date) FROM checkins GROUP BY member_id"):
        if day and day > out.get(mid, ""): out[mid] = day
    return out


def inactive_ids(d, today=None):
    """People on the roster with no Going or check-in for the club's inactive days. Never staff."""
    ensure(d)
    today = today or dt.date.today()
    cut = (today - dt.timedelta(days=settings(d)["inactive_days"])).isoformat()
    seen = last_active(d)
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    return {m["id"] for m in d.execute("SELECT * FROM members WHERE removed_at IS NULL")
            if not _staff(m, cols) and (seen.get(m["id"]) or "") < cut}


def run_removals(d, today=None):
    """Mark removed everyone inactive for inactive_days + remove_days. Returns how many. Nothing when removal is off."""
    s = settings(d)
    if not s["remove_days"]: return 0
    today = today or dt.date.today()
    cut = (today - dt.timedelta(days=s["inactive_days"] + s["remove_days"])).isoformat()
    seen = last_active(d)
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    gone = [m["id"] for m in d.execute("SELECT * FROM members WHERE removed_at IS NULL")
            if not _staff(m, cols) and (seen.get(m["id"]) or "") < cut]
    for mid in gone:
        d.execute("UPDATE members SET removed_at=? WHERE id=?", (today.isoformat(), mid))
    return len(gone)


def leave(d, member_id, today=None):
    """They leave the group themselves (Settings › Leave): off the roster like a removal, nothing deleted."""
    ensure(d)
    today = today or dt.date.today()
    d.execute("UPDATE members SET removed_at=?, removed_why='left' WHERE id=?", (today.isoformat(), member_id))


def left_on_purpose(member):
    return "removed_why" in member.keys() and (member["removed_why"] or "") == "left"


def rejoin(d, member_id):
    ensure(d)
    d.execute("UPDATE members SET removed_at=NULL, removed_why=NULL WHERE id=?", (member_id,))
