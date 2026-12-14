"""Sports and requirements (Slice 2, migration M5).

A sport's insurance pick decides what it can ask (decision of Dec 14): No insurance asks nothing; Self-insured asks only
what the group adds; an Association comes preset with its membership fields, and the group adds its own on top.

One source per concept, extended in place so nothing has to be kept in step:
  programs.governing_body   the insurance pick: 'none', 'self', or an association slug ('usawp', 'usms'); a group's
                            older custom body ('gb<id>') reads through governing_bodies.association (Slice 1)
  program_rules             the group's own requirements per sport (who, and whether scheduled events ask for it)
  member_reqs               a member's dates for those requirements (Date completed, Valid until)

New tables hold only what didn't exist before (GROUP step 0004_sport_requirements):
  sport_associations        per sport: who the association's membership applies to, and whether it's asked at all
  sport_assoc_asks          per sport and association field: when it's asked (events, competitions, both) or admin-only
  requirement_fields        typed fields a group adds to its own requirement (date, number, text, single, multi choice)
  member_req_values         a member's answers to those added fields
  rule_competitions         group requirements also asked before a competition

With no row in the new tables, every sport behaves exactly as it does today (see DEFAULT_ASKS and _assoc_on), so
clearance per sport is unchanged for every member until an admin changes a setting. Checks are by hand only: nothing
here looks anything up.
"""
import clubadmin
import migrations
import records

ASKS = ("both", "events", "competitions", "admin")
ASK_WORDS = {"both": "Scheduled events · Competitions", "events": "Scheduled events", "competitions": "Competitions",
             "admin": "Admins fill it in"}
# Today: an association's number and date are what clears someone; type and sex are kept by admins.
DEFAULT_ASKS = {"number": "both", "expires": "both"}
FIELD_KINDS = (("date", "Date"), ("number", "Number"), ("text", "Text"), ("choice", "Single select"), ("multi", "Multi select"))
ROLE_CODES = ("athlete", "coach", "referee")
# The two dates every group requirement already has, stored on member_reqs (not copied anywhere).
# Admins record answers to added fields on the check-in sheet (Slice 4). Until that ships, added fields are defined and
# shown but don't hold anyone back, since nobody could record an answer yet.
ANSWERS_RECORDED = False
COMPLETED = {"key": "completed", "label": "Date completed", "kind": "date", "choices": [], "required": 1, "expires": 0, "builtin": True}
EXPIRES = {"key": "expires", "label": "Valid until", "kind": "date", "choices": [], "required": 1, "expires": 1, "builtin": True}


@migrations.step(migrations.GROUP, "0004_sport_requirements", "Sport requirements: typed fields and when each is asked")
def _group_tables(conn):
    conn.execute("""CREATE TABLE sport_associations(program_id INTEGER PRIMARY KEY, roles TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1)""")
    conn.execute("""CREATE TABLE sport_assoc_asks(program_id INTEGER NOT NULL, field TEXT NOT NULL,
        ask TEXT NOT NULL CHECK (ask IN ('both','events','competitions','admin')), PRIMARY KEY(program_id, field))""")
    conn.execute("""CREATE TABLE requirement_fields(requirement_id INTEGER NOT NULL, key TEXT NOT NULL, label TEXT NOT NULL,
        kind TEXT NOT NULL CHECK (kind IN ('date','number','text','choice','multi')), choices TEXT NOT NULL DEFAULT '',
        required INTEGER NOT NULL DEFAULT 1, expires INTEGER NOT NULL DEFAULT 0, sort INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(requirement_id, key))""")
    conn.execute("""CREATE TABLE member_req_values(member_id INTEGER NOT NULL, requirement_id INTEGER NOT NULL,
        field TEXT NOT NULL, value TEXT NOT NULL DEFAULT '', entered_by TEXT NOT NULL DEFAULT '', entered_at TEXT NOT NULL DEFAULT '',
        PRIMARY KEY(member_id, requirement_id, field))""")
    conn.execute("CREATE TABLE rule_competitions(rule_id INTEGER PRIMARY KEY)")


def _has(conn, table):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


def _csv(value):
    return [p.strip() for p in str(value or "").split(",") if p.strip()]


# ---------- insurance ----------

def insurance(conn, program):
    """'none', 'self', or the association slug for one sport. A group's own body that no association matches reads as
    'self': the group set it up, and it asks only what the group adds (today nothing is checked for it either)."""
    code = (program["governing_body"] or "none").strip()
    if code in ("none", "self"):
        return code
    return records.sport_association(conn, code) or "self"


def _assoc_on(program):
    """Today's rule: a sport checks its association's record only when its pick is the association itself (usawp,
    usms). A group's own body (gb<id>) never was checked, so it starts off until an admin turns it on."""
    code = (program["governing_body"] or "").strip()
    return code in records.SLUGS


def assoc_settings(conn, platform, program):
    """{slug, name, on, roles, asks: {field: ask}, fields} for a sport insured through an association, else None."""
    slug = records.sport_association(conn, program["governing_body"])
    if not slug:
        return None
    row = None
    if _has(conn, "sport_associations"):
        row = conn.execute("SELECT roles, active FROM sport_associations WHERE program_id=?", (program["id"],)).fetchone()
    fields = records.fields(platform, slug)
    asks = {f["key"]: DEFAULT_ASKS.get(f["key"], "admin") for f in fields}
    if _has(conn, "sport_assoc_asks"):
        for field, ask in conn.execute("SELECT field, ask FROM sport_assoc_asks WHERE program_id=?", (program["id"],)):
            if field in asks:
                asks[field] = ask
    return {"slug": slug, "name": records.name(platform, slug), "fields": fields, "asks": asks,
            "on": bool(row[1]) if row else _assoc_on(program), "roles": _csv(row[0]) if row else []}


def save_assoc_settings(conn, platform, program, roles, asks, on=True):
    """Who the association's membership applies to and when each field is asked. The caller commits."""
    s = assoc_settings(conn, platform, program)
    if not s:
        raise ValueError("Pick an association first.")
    roles = [r for r in roles if r in ROLE_CODES]
    conn.execute("""INSERT INTO sport_associations(program_id, roles, active) VALUES(?,?,?)
        ON CONFLICT(program_id) DO UPDATE SET roles=excluded.roles, active=excluded.active""",
                 (program["id"], ",".join(roles), 1 if on else 0))
    for f in s["fields"]:
        ask = asks.get(f["key"])
        if ask in ASKS:
            conn.execute("""INSERT INTO sport_assoc_asks(program_id, field, ask) VALUES(?,?,?)
                ON CONFLICT(program_id, field) DO UPDATE SET ask=excluded.ask""", (program["id"], f["key"], ask))


def _asked(ask, context):
    return ask == "both" or ask == context


# ---------- the group's own requirements ----------

def req_fields(conn, req):
    """What members fill in for one group requirement: its stored fields, or the date it has always had (Valid until
    when it tracks expiration, else Date completed)."""
    rows = []
    if _has(conn, "requirement_fields"):
        rows = conn.execute("""SELECT key, label, kind, choices, required, expires FROM requirement_fields
            WHERE requirement_id=? ORDER BY sort, key""", (req["id"],)).fetchall()
    if not rows:
        return [dict(EXPIRES if req["expires"] else COMPLETED)]
    out = []
    for key, label, kind, choices, required, expires in rows:
        base = EXPIRES if key == "expires" else COMPLETED if key == "completed" else None
        out.append({"key": key, "label": label, "kind": kind, "choices": [c for c in (choices or "").split("\n") if c],
                    "required": required, "expires": expires, "builtin": bool(base)})
    return out


def save_req_fields(conn, req_id, fields):
    """Replace a group requirement's field list (the builtin date keeps its key, so member_reqs stays its store)."""
    conn.execute("DELETE FROM requirement_fields WHERE requirement_id=?", (req_id,))
    for i, f in enumerate(fields):
        if f["kind"] not in dict(FIELD_KINDS):
            raise ValueError("Pick an answer type.")
        conn.execute("""INSERT INTO requirement_fields(requirement_id, key, label, kind, choices, required, expires, sort)
            VALUES(?,?,?,?,?,?,?,?)""", (req_id, f["key"], f["label"][:80], f["kind"], "\n".join(f.get("choices") or []),
                                         1 if f.get("required") else 0, 1 if f.get("expires") and f["kind"] == "date" else 0, i))


def field_key(label, taken):
    base = "".join(ch if ch.isalnum() else "_" for ch in label.lower()).strip("_")[:24] or "field"
    key, n = base, 2
    while key in taken or key in ("completed", "expires"):
        key, n = "%s_%d" % (base, n), n + 1
    return key


def competitions(conn, rule_id):
    return _has(conn, "rule_competitions") and bool(conn.execute("SELECT 1 FROM rule_competitions WHERE rule_id=?", (rule_id,)).fetchone())


def set_competitions(conn, rule_id, on):
    if on:
        conn.execute("INSERT OR IGNORE INTO rule_competitions(rule_id) VALUES(?)", (rule_id,))
    else:
        conn.execute("DELETE FROM rule_competitions WHERE rule_id=?", (rule_id,))


def _values(conn, member_id, req_id):
    if not _has(conn, "member_req_values"):
        return {}
    return {r[0]: r[1] for r in conn.execute("SELECT field, value FROM member_req_values WHERE member_id=? AND requirement_id=?",
                                            (member_id, req_id))}


def _req_met(conn, member, req, fields, today):
    """Today's rule for a group requirement (clubadmin._req_met), and every added required field answered."""
    if not clubadmin._req_met(conn, member, req, {"verification": "manual"}, today):
        return False
    extra = [f for f in fields if not f["builtin"] and f["required"]] if ANSWERS_RECORDED else []
    vals = _values(conn, member["id"], req["id"]) if extra else {}
    for f in extra:
        v = (vals.get(f["key"]) or "").strip()
        if not v or (f["expires"] and v[:10] < today):
            return False
    return True


# ---------- clearance ----------

def eligibility(conn, platform, member, program, activity, role, today, context="events"):
    """Clearance for one active sport, from the association settings and the group's own rules.
    {"applied", "status": Cleared | Pending verification | Action needed, "missing": [names]}.
    With default settings this equals clubadmin.eligibility for every member (tested)."""
    if not program or not program["active"]:
        return {"applied": False, "status": "", "missing": []}
    missing, pending = [], False
    s = assoc_settings(conn, platform, program)
    if s and s["on"] and (not s["roles"] or role in s["roles"]):
        asked = [k for k, a in s["asks"].items() if _asked(a, context)]
        if asked:
            rec = records.record(conn, member["id"], s["slug"]) or {"status": "", "values": {}}
            status = rec["status"] or ""
            until = str(rec["values"].get("expires") or "")[:10]
            dated = "expires" not in asked or (until and until >= today)
            if status == "pending":
                pending = True
            elif not (status == "verified" and dated):
                missing.append(_assoc_label(s))
    # Requirements linked only through requirement_scopes (no per-sport rule) keep today's reading.
    for req in conn.execute("SELECT * FROM requirements WHERE active=1").fetchall():
        scope = conn.execute("SELECT * FROM requirement_scopes WHERE requirement_id=?", (req["id"],)).fetchone()
        if not scope or scope["review_status"] != "active" or not scope["affects_clearance"]:
            continue
        if not conn.execute("SELECT 1 FROM requirement_programs WHERE requirement_id=? AND program_id=?", (req["id"], program["id"])).fetchone():
            continue
        if conn.execute("SELECT 1 FROM program_rules WHERE program_id=? AND requirement_id=?", (program["id"], req["id"])).fetchone():
            continue
        acts = _csv(scope["activities"])
        if acts and activity and activity not in acts:
            continue
        if not clubadmin._role_ok(scope, role):
            continue
        if not clubadmin._req_met(conn, member, req, scope, today):
            missing.append(req["name"])
    for rule in conn.execute("""SELECT r.*, q.name, q.kind FROM program_rules r
            JOIN requirements q ON q.id=r.requirement_id WHERE r.program_id=? AND q.active=1""", (program["id"],)).fetchall():
        if (rule["kind"] or "") == "membership":
            continue  # the association's own membership, asked above
        on = rule["enforced"] if context == "events" else competitions(conn, rule["id"])
        if not on or not clubadmin._role_ok(rule, role):
            continue
        req = {"id": rule["requirement_id"], "name": rule["name"], "expires": 1 if rule["tracks_expiration"] else 0}
        if not _req_met(conn, member, req, req_fields(conn, req), today):
            missing.append(rule["name"])
    if missing:
        return {"applied": True, "status": "Action needed", "missing": missing}
    if pending:
        return {"applied": True, "status": "Pending verification", "missing": []}
    return {"applied": True, "status": "Cleared", "missing": []}


_OLD_NAMES = {"usawp": "USA Water Polo membership", "usms": "USMS membership"}


def _assoc_label(s):
    return _OLD_NAMES.get(s["slug"]) or "%s membership" % s["name"]

