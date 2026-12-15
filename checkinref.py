"""Slice 4 (M8): a check-in belongs to one event.

checkins.event_ref uses the key charges already use ("practice:12", "lineup:4"). Existing check-ins are matched by
date and place: the one event that day, or the one whose place matches when there are several. A check-in that still
matches two events on one day is left unlinked. Nothing else about a check-in changes. New check-ins also keep
what wasn't on file when they were checked in anyway (checkins.anyway); older ones stay blank.
"""
import migrations


def _has(conn, table):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


def _norm(text):
    return " ".join(str(text or "").lower().split())


def day_events(conn, date):
    """[(ref, place)] for the practices and published Lineup events on one day, cancelled practices left out."""
    out = []
    if _has(conn, "practices"):
        cols = {r[1] for r in conn.execute("PRAGMA table_info(practices)")}
        month = " AND COALESCE(date_precision,'exact')!='month'" if "date_precision" in cols else ""
        for pid, place in conn.execute("SELECT id, location FROM practices WHERE date=? AND COALESCE(cancelled,0)=0%s ORDER BY id" % month, (date,)):
            out.append(("practice:%d" % pid, place or ""))
    if _has(conn, "lineup_events"):
        cols = {r[1] for r in conn.execute("PRAGMA table_info(lineup_events)")}
        if {"status", "date"} <= cols:
            end = "COALESCE(NULLIF(end_date,''), date)" if "end_date" in cols else "date"
            place = ", ".join(c for c in ("venue", "city") if c in cols) or "''"
            for row in conn.execute("SELECT id, %s FROM lineup_events WHERE status='published' AND date<=? AND %s>=? ORDER BY id" % (place, end),
                                    (date, date)):
                out.append(("lineup:%d" % row[0], " ".join(str(x or "") for x in row[1:])))
    return out


def match(events, place):
    """The one event a check-in belongs to, or '' when the day has none or two still fit."""
    if len(events) == 1:
        return events[0][0]
    want = _norm(place)
    if not want:
        return ""
    hits = [ref for ref, where in events if _norm(where) and (_norm(where) in want or want in _norm(where))]
    return hits[0] if len(hits) == 1 else ""


def ref_for_key(key):
    """A7's event key (p-12, l-4) as an event_ref (practice:12, lineup:4)."""
    kind, _, num = str(key or "").partition("-")
    if kind in ("p", "l") and num.isdigit():
        return "%s:%s" % ("practice" if kind == "p" else "lineup", num)
    return ""


@migrations.step(migrations.GROUP, "0005_checkin_event_ref", "Check-ins belong to one event, matched by date and place")
def _event_ref(conn):
    conn.execute("ALTER TABLE checkins ADD COLUMN event_ref TEXT")
    conn.execute("ALTER TABLE checkins ADD COLUMN anyway TEXT")  # what wasn't on file when they were checked in anyway
    days = {}
    for cid, date, place in conn.execute("SELECT id, practice_date, location FROM checkins").fetchall():
        if date not in days:
            days[date] = day_events(conn, date)
        ref = match(days[date], place)
        if ref:
            conn.execute("UPDATE checkins SET event_ref=? WHERE id=?", (ref, cid))
