"""Insurance records in typed fields (Slice 1: migrations M2 and M3).

An association is a governing body that insures a sport (decision: "Association", a platform-wide list only the
platform owner approves). Each association defines typed fields (text, number, date, single or multiple choice), and a
person's record for it is a status, who checked it by hand and when, and one value per field.

Where things live
  regulars.db   associations, association_fields, association_requests (group names that match no association)
  group file    person_associations (status, checked_by, checked_at) and association_values (one row per field)

Nothing is re-entered and nothing is lost. M3 copies every existing USA Water Polo record from the members columns
(usawp_number, usawp_valid_until, usawp_status, usawp_verified_by/at, membership_type, legal_gender) and every other
association from external_memberships. Those source columns stay and are still written by today's code; triggers keep
the typed rows equal to them on every write, from any code path or group, until a later slice moves the last reader.
usawp_raw, verify_requests and usawp_submits stay as history.

There is no automatic lookup anywhere: an admin checks a number on the association's own site and records it here.
"""
import sqlite3

import migrations

KINDS = ("text", "number", "date", "choice", "multi")

# The platform's starting list. slug is the key every group file stores; it never changes once shipped.
# Fields: (key, label, kind, choices, role). role tells the app what a field means for clearance.
CATALOG = (
    {"slug": "usawp", "name": "USA Water Polo", "short": "USAWP", "fields": (
        ("number", "Member number", "text", (), "number"),
        ("type", "Membership type", "choice", ("Athlete", "Coach", "Referee"), "type"),
        ("expires", "Valid until", "date", (), "expires"),
        ("sex", "Legal sex", "choice", (), "sex"),
    )},
    {"slug": "usms", "name": "US Masters Swimming", "short": "USMS", "fields": (
        ("number", "Member number", "text", (), "number"),
        ("type", "Membership type", "choice", (), "type"),
        ("starts", "Valid from", "date", (), ""),
        ("expires", "Valid until", "date", (), "expires"),
    )},
)
SLUGS = tuple(a["slug"] for a in CATALOG)
USAWP = "usawp"
# members columns that hold the USA Water Polo record today -> its typed field
USAWP_COLUMNS = (("usawp_number", "number"), ("membership_type", "type"), ("usawp_valid_until", "expires"),
                 ("legal_gender", "sex"))


def match(name):
    """The catalog slug for a group's governing-body name or short name, or '' when none matches."""
    n = " ".join(str(name or "").lower().split())
    if not n:
        return ""
    for a in CATALOG:
        if n in (a["name"].lower(), a["short"].lower(), a["slug"]):
            return a["slug"]
    return ""


# ---------- M2: associations on the platform ----------

@migrations.step(migrations.PLATFORM, "0002_associations", "Associations and their typed fields")
def _platform_associations(conn):
    conn.execute("""CREATE TABLE associations(slug TEXT PRIMARY KEY, name TEXT NOT NULL, short TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'approved', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("""CREATE TABLE association_fields(association TEXT NOT NULL, key TEXT NOT NULL, label TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('text','number','date','choice','multi')), choices TEXT NOT NULL DEFAULT '',
        role TEXT NOT NULL DEFAULT '', sort INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(association, key))""")
    conn.execute("""CREATE TABLE association_requests(id INTEGER PRIMARY KEY, group_slug TEXT NOT NULL, name TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(group_slug, name))""")
    for a in CATALOG:
        conn.execute("INSERT INTO associations(slug, name, short) VALUES(?,?,?)", (a["slug"], a["name"], a["short"]))
        for i, (key, label, kind, choices, role) in enumerate(a["fields"]):
            conn.execute("INSERT INTO association_fields(association, key, label, kind, choices, role, sort) VALUES(?,?,?,?,?,?,?)",
                         (a["slug"], key, label, kind, "\n".join(choices), role, i))
    # Each group's own governing bodies that match no association become requests for the platform owner. Group files
    # are only read here (read-only), never written.
    try:
        groups = conn.execute("SELECT slug, db_file FROM groups").fetchall()
    except sqlite3.OperationalError:
        groups = []
    for slug, path in groups:
        for name in _group_body_names(path):
            if not match(name):
                conn.execute("INSERT OR IGNORE INTO association_requests(group_slug, name) VALUES(?,?)", (slug, name))


def _group_body_names(path):
    try:
        src = sqlite3.connect("file:%s?mode=ro" % str(path).replace("?", "%3f").replace("#", "%23"), uri=True)
    except sqlite3.Error:
        return []
    try:
        return [r[0] for r in src.execute("SELECT name FROM governing_bodies") if (r[0] or "").strip()]
    except sqlite3.Error:
        return []
    finally:
        src.close()


# ---------- M3: each group's records in typed fields ----------

def _cols(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


_HAS_USAWP = ("COALESCE(NEW.usawp_number,'')!='' OR COALESCE(NEW.usawp_valid_until,'')!='' "
              "OR COALESCE(NEW.usawp_verified_by,'')!='' OR COALESCE(NEW.usawp_status,'unknown') NOT IN ('','unknown')")
_USAWP_UPSERT = """
    INSERT INTO person_associations(member_id, association, status, checked_by, checked_at, updated_at)
      VALUES(NEW.id, 'usawp', COALESCE(NEW.usawp_status,'unknown'), COALESCE(NEW.usawp_verified_by,''),
             COALESCE(NEW.usawp_verified_at,''), datetime('now'))
      ON CONFLICT(member_id, association) DO UPDATE SET status=excluded.status, checked_by=excluded.checked_by,
        checked_at=excluded.checked_at, updated_at=excluded.updated_at;
    INSERT INTO association_values(member_id, association, field, value) VALUES
      (NEW.id, 'usawp', 'number', COALESCE(NEW.usawp_number,'')),
      (NEW.id, 'usawp', 'type', COALESCE(NEW.membership_type,'')),
      (NEW.id, 'usawp', 'expires', COALESCE(NEW.usawp_valid_until,'')),
      (NEW.id, 'usawp', 'sex', COALESCE(NEW.legal_gender,''))
      ON CONFLICT(member_id, association, field) DO UPDATE SET value=excluded.value;"""
_EXTERNAL_UPSERT = """
    INSERT INTO person_associations(member_id, association, status, checked_by, checked_at, updated_at)
      VALUES(NEW.member_id, NEW.body, NEW.status, NEW.verified_by, NEW.verified_at, datetime('now'))
      ON CONFLICT(member_id, association) DO UPDATE SET status=excluded.status, checked_by=excluded.checked_by,
        checked_at=excluded.checked_at, updated_at=excluded.updated_at;
    INSERT INTO association_values(member_id, association, field, value) VALUES
      (NEW.member_id, NEW.body, 'number', NEW.number),
      (NEW.member_id, NEW.body, 'type', NEW.membership_type),
      (NEW.member_id, NEW.body, 'starts', NEW.valid_from),
      (NEW.member_id, NEW.body, 'expires', NEW.valid_until)
      ON CONFLICT(member_id, association, field) DO UPDATE SET value=excluded.value;"""


@migrations.step(migrations.GROUP, "0002_association_records", "Insurance records move into typed fields; nothing re-entered")
def _group_records(conn):
    conn.execute("""CREATE TABLE person_associations(member_id INTEGER NOT NULL, association TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'unknown', checked_by TEXT NOT NULL DEFAULT '', checked_at TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL DEFAULT '', PRIMARY KEY(member_id, association))""")
    conn.execute("""CREATE TABLE association_values(member_id INTEGER NOT NULL, association TEXT NOT NULL,
        field TEXT NOT NULL, value TEXT NOT NULL DEFAULT '', PRIMARY KEY(member_id, association, field))""")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "governing_bodies" in tables:  # which association each of the group's bodies is; unmatched stay '' (a request)
        if "association" not in _cols(conn, "governing_bodies"):
            conn.execute("ALTER TABLE governing_bodies ADD COLUMN association TEXT NOT NULL DEFAULT ''")
        for gid, name, short in conn.execute("SELECT id, name, short FROM governing_bodies").fetchall():
            slug = match(name) or match(short)
            if slug:
                conn.execute("UPDATE governing_bodies SET association=? WHERE id=?", (slug, gid))
    if "members" in tables and {c for c, _ in USAWP_COLUMNS} | {"usawp_status", "usawp_verified_by", "usawp_verified_at"} <= _cols(conn, "members"):
        when = "WHEN %s OR EXISTS(SELECT 1 FROM person_associations WHERE member_id=NEW.id AND association='usawp')" % _HAS_USAWP
        conn.execute("CREATE TRIGGER records_members_insert AFTER INSERT ON members WHEN %s BEGIN %s END" % (_HAS_USAWP, _USAWP_UPSERT))
        conn.execute("""CREATE TRIGGER records_members_update AFTER UPDATE OF usawp_number, usawp_valid_until, usawp_status,
            usawp_verified_by, usawp_verified_at, membership_type, legal_gender ON members %s BEGIN %s END""" % (when, _USAWP_UPSERT))
        conn.execute("""CREATE TRIGGER records_members_delete AFTER DELETE ON members BEGIN
            DELETE FROM association_values WHERE member_id=OLD.id; DELETE FROM person_associations WHERE member_id=OLD.id; END""")
        # Backfill: fire the update trigger's logic for every existing record by copying straight from the columns.
        conn.execute("""INSERT INTO person_associations(member_id, association, status, checked_by, checked_at, updated_at)
            SELECT id, 'usawp', COALESCE(usawp_status,'unknown'), COALESCE(usawp_verified_by,''), COALESCE(usawp_verified_at,''),
                   datetime('now') FROM members WHERE %s""" % _HAS_USAWP.replace("NEW.", ""))
        for col, field in USAWP_COLUMNS:
            conn.execute("""INSERT INTO association_values(member_id, association, field, value)
                SELECT m.id, 'usawp', ?, COALESCE(m.%s,'') FROM members m
                JOIN person_associations p ON p.member_id=m.id AND p.association='usawp'""" % col, (field,))
    if "external_memberships" in tables:
        # USA Water Polo lives on the members columns; an external row for it counts only where those are empty.
        conn.execute("""CREATE TRIGGER records_external_insert AFTER INSERT ON external_memberships
            WHEN NEW.body!='usawp' BEGIN %s END""" % _EXTERNAL_UPSERT)
        conn.execute("""CREATE TRIGGER records_external_update AFTER UPDATE ON external_memberships
            WHEN NEW.body!='usawp' BEGIN %s END""" % _EXTERNAL_UPSERT)
        rows = conn.execute("""SELECT member_id, body, number, membership_type, status, valid_from, valid_until, verified_by,
            verified_at FROM external_memberships e WHERE body!='usawp' OR NOT EXISTS(SELECT 1 FROM person_associations p
            WHERE p.member_id=e.member_id AND p.association='usawp')""").fetchall()
        for mid, body, number, mtype, status, start, until, by, at in rows:
            conn.execute("""INSERT INTO person_associations(member_id, association, status, checked_by, checked_at, updated_at)
                VALUES(?,?,?,?,?,datetime('now'))""", (mid, body, status, by, at))
            conn.executemany("INSERT INTO association_values(member_id, association, field, value) VALUES(?,?,?,?)",
                             [(mid, body, "number", number), (mid, body, "type", mtype), (mid, body, "starts", start),
                              (mid, body, "expires", until)])


# ---------- reading and writing ----------

def fields(platform_conn, slug):
    """[{key, label, kind, choices, role}] for one association, in order. Falls back to the catalog before M2 runs."""
    try:
        rows = platform_conn.execute("""SELECT key, label, kind, choices, role FROM association_fields
            WHERE association=? ORDER BY sort""", (slug,)).fetchall()
    except (sqlite3.OperationalError, AttributeError):
        rows = []
    if rows:
        return [{"key": r[0], "label": r[1], "kind": r[2], "choices": [c for c in (r[3] or "").split("\n") if c], "role": r[4]}
                for r in rows]
    for a in CATALOG:
        if a["slug"] == slug:
            return [{"key": k, "label": l, "kind": kd, "choices": list(ch), "role": ro} for k, l, kd, ch, ro in a["fields"]]
    return []


def name(platform_conn, slug):
    try:
        row = platform_conn.execute("SELECT name FROM associations WHERE slug=?", (slug,)).fetchone()
    except (sqlite3.OperationalError, AttributeError):
        row = None
    if row:
        return row[0]
    return next((a["name"] for a in CATALOG if a["slug"] == slug), "")


def record(conn, member_id, slug):
    """{status, checked_by, checked_at, values: {field: value}} for one member and association, or None."""
    try:
        head = conn.execute("""SELECT status, checked_by, checked_at FROM person_associations
            WHERE member_id=? AND association=?""", (member_id, slug)).fetchone()
    except sqlite3.OperationalError:
        return None
    if not head:
        return None
    values = {r[0]: r[1] for r in conn.execute("""SELECT field, value FROM association_values
        WHERE member_id=? AND association=?""", (member_id, slug))}
    return {"status": head[0], "checked_by": head[1], "checked_at": head[2], "values": values}


def save_check(conn, member_id, slug, values, status, checked_by, checked_at):
    """An admin's hand check. USA Water Polo writes its members columns (the triggers copy them into the typed rows,
    and other groups get them through the usual person sync); any other association writes external_memberships.
    The caller commits."""
    v = {k: str(values.get(k) or "").strip() for k in values}
    if slug == USAWP:
        sets, args = ["usawp_status=?", "usawp_verified_by=?", "usawp_verified_at=?"], [status, checked_by, checked_at]
        for col, field in USAWP_COLUMNS:
            if field in v:
                sets.append("%s=?" % col); args.append(v[field] or None)
        conn.execute("UPDATE members SET %s WHERE id=?" % ", ".join(sets), args + [member_id])
        return
    # Fields left out keep what is on file, so a partial save (the member's number alone) never blanks the rest.
    try:
        cur = conn.execute("""SELECT number, membership_type, valid_from, valid_until FROM external_memberships
            WHERE member_id=? AND body=?""", (member_id, slug)).fetchone()
    except sqlite3.OperationalError:
        cur = None
    for key, i in (("number", 0), ("type", 1), ("starts", 2), ("expires", 3)):
        if key not in v:
            v[key] = (cur[i] or "") if cur else ""
    conn.execute("""INSERT INTO external_memberships(member_id, body, number, membership_type, status, valid_from,
        valid_until, verified_by, verified_at) VALUES(?,?,?,?,?,?,?,?,?)
        ON CONFLICT(member_id, body) DO UPDATE SET number=excluded.number, membership_type=excluded.membership_type,
        status=excluded.status, valid_from=excluded.valid_from, valid_until=excluded.valid_until,
        verified_by=excluded.verified_by, verified_at=excluded.verified_at""",
                 (member_id, slug, v.get("number", ""), v.get("type", ""), status, v.get("starts", ""), v.get("expires", ""),
                  checked_by, checked_at))


def sport_association(conn, code):
    """The association slug behind a sport's governing-body code (programs.governing_body): a catalog slug as is, a
    group's own body (gb<id>) through governing_bodies.association, '' for Self-insured, None and anything unmatched."""
    code = str(code or "").strip()
    if code in SLUGS:
        return code
    if code.startswith("gb") and code[2:].isdigit():
        try:
            row = conn.execute("SELECT association FROM governing_bodies WHERE id=?", (int(code[2:]),)).fetchone()
        except sqlite3.OperationalError:
            return ""
        return (row[0] or "") if row else ""
    return ""


def group_associations(conn):
    """[(slug, [sport names])] for the group's active sports that are insured through an association, first sport first."""
    out = {}
    try:
        rows = conn.execute("SELECT name, governing_body FROM programs WHERE active=1 ORDER BY id").fetchall()
    except sqlite3.OperationalError:
        return []
    for sport, code in rows:
        slug = sport_association(conn, code)
        if slug:
            out.setdefault(slug, []).append(sport)
    return list(out.items())
