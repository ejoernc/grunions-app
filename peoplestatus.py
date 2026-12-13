"""People over time (D-118): Active · Inactive · Removed · Banned, set per sport.

Inactive is a counting status only: the person stays in chats, notifications and Going, but is left out of member
stats and attention counts. Removed takes them off the team (members.joined=0, the existing remove): off rosters,
chats and notifications; their history stays and /join brings them back. Banned is Removed plus their email and
phone can never join again. Never mark inactive (members.never_inactive) skips both automatic steps; coaches,
admins and the board always skip them. Additive columns only; nothing here deletes a row.
"""
import datetime as dt

MEMBER_COLUMNS = (
    ("team_status", "TEXT NOT NULL DEFAULT ''"),     # '' active · inactive · removed · banned
    ("status_since", "TEXT NOT NULL DEFAULT ''"),    # YYYY-MM-DD the status started
    ("never_inactive", "INTEGER NOT NULL DEFAULT 0"),
)
PROGRAM_COLUMNS = (
    ("inactive_days", "INTEGER NOT NULL DEFAULT 0"),  # 0 = off
    ("remove_rule", "TEXT NOT NULL DEFAULT ''"),      # '' off · days · date
    ("remove_days", "INTEGER NOT NULL DEFAULT 0"),
    ("remove_date", "TEXT NOT NULL DEFAULT ''"),      # MM-DD, every year
)
ACTIVE_SQL = "COALESCE(team_status,'')=''"


def ensure(d):
    for table, cols in (("members", MEMBER_COLUMNS), ("programs", PROGRAM_COLUMNS)):
        have = {r[1] for r in d.execute("PRAGMA table_info(%s)" % table)}
        if not have:
            continue  # created later (clubadmin.ensure); its columns are added on the next call
        for c, t in cols:
            if c not in have:
                d.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, c, t))
    d.execute("""CREATE TABLE IF NOT EXISTS banned_contacts(
        id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
        at TEXT NOT NULL DEFAULT '', by_id INTEGER)""")


def exempt(d, m):
    """Never marked inactive or removed automatically: the never list, coaches, admins, the board, system rows."""
    if (m["role"] or "") in ("system", "coach") or m["is_admin"]:
        return True
    keys = m.keys()
    if "board_member" in keys and m["board_member"]:
        return True
    if "never_inactive" in keys and m["never_inactive"]:
        return True
    try:
        if d.execute("SELECT 1 FROM program_coaches WHERE member_id=? LIMIT 1", (m["id"],)).fetchone():
            return True
    except Exception:
        pass
    return False


def rule_text(prog):
    """One line for the sport page: Inactive after 120 days · removed after 1 year / on Jan 1 / Off."""
    days = int(prog["inactive_days"] or 0) if "inactive_days" in prog.keys() else 0
    if not days:
        return "Off"
    out = "Inactive after %d days" % days
    rule = prog["remove_rule"] or ""
    if rule == "days" and int(prog["remove_days"] or 0):
        n = int(prog["remove_days"])
        out += " · removed after %s" % ("1 year" if n == 365 else "%d days" % n)
    elif rule == "date" and prog["remove_date"]:
        try:
            when = dt.date(2001, *map(int, prog["remove_date"].split("-")))
            out += " · removed on %s %d" % (when.strftime("%b"), when.day)
        except ValueError:
            pass
    return out


def save_rules(d, prog, form):
    """Mark inactive after N days; Remove from team after N days or on a set date each year (never sooner than inactive)."""
    def num(key):
        raw = str(form.get(key) or "").strip()
        if not raw:
            return 0
        if not raw.isdigit():
            raise ValueError("Use a number of days.")
        return int(raw)
    days = num("inactive_days")
    rule = form.get("remove_rule") if form.get("remove_rule") in ("days", "date") else ""
    rdays, rdate = 0, ""
    if days and rule == "days":
        rdays = num("remove_days")
        if rdays and rdays <= days:
            raise ValueError("Removal can’t be sooner than inactive.")
        if not rdays:
            rule = ""
    elif days and rule == "date":
        raw = str(form.get("remove_date") or "").strip()
        try:
            day = dt.date.fromisoformat(raw[:10]) if len(raw) >= 10 else dt.date(2001, *map(int, raw.split("-")))
            rdate = "%02d-%02d" % (day.month, day.day)
        except (ValueError, TypeError):
            raise ValueError("Pick the date people are removed each year.")
    else:
        rule = ""
    d.execute("UPDATE programs SET inactive_days=?, remove_rule=?, remove_days=?, remove_date=? WHERE id=?",
              (days, rule, rdays, rdate, prog["id"]))


def _key(name):
    return " ".join(str(name or "").split()).casefold()


def last_sessions(d, mid, today):
    """{sport name (casefolded): last date} from Going on past sessions and check-ins."""
    out = {}
    for r in d.execute("""SELECT p.sport, MAX(p.date) AS last FROM rsvps r JOIN practices p ON p.id=r.practice_id
            WHERE r.member_id=? AND r.going=1 AND p.date<=? AND COALESCE(p.cancelled,0)=0 GROUP BY p.sport""", (mid, today)):
        out[_key(r["sport"] or "Water Polo")] = r["last"]
    for r in d.execute("""SELECT p.sport, MAX(c.practice_date) AS last FROM checkins c JOIN practices p ON p.date=c.practice_date
            WHERE c.member_id=? AND c.practice_date<=? GROUP BY p.sport""", (mid, today)):
        k = _key(r["sport"] or "Water Polo")
        if r["last"] and r["last"] > out.get(k, ""):
            out[k] = r["last"]
    return out


def _covered(d, mid, today):
    """An active plan or trial keeps someone active, whatever the attendance."""
    try:
        if d.execute("""SELECT 1 FROM access_entitlements WHERE member_id=? AND status='active'
                AND (valid_from='' OR valid_from<=?) AND (paid_through='' OR paid_through>=?) LIMIT 1""", (mid, today, today)).fetchone():
            return True
    except Exception:
        pass
    return False


def set_status(d, mid, status, today, by_id=None):
    """status: '' (active) · inactive · removed · banned. Removed and banned also set joined=0 (the existing remove);
    back to active sets joined=1. Banned records the email and phone so they can't join again."""
    today = str(today)[:10]
    if status in ("removed", "banned"):
        d.execute("UPDATE members SET team_status=?, status_since=?, joined=0 WHERE id=?", (status, today, mid))
    elif status == "inactive":
        d.execute("UPDATE members SET team_status='inactive', status_since=? WHERE id=?", (today, mid))
    else:
        d.execute("UPDATE members SET team_status='', status_since=? WHERE id=?", (today, mid))
    if status == "banned":
        m = d.execute("SELECT email, phone FROM members WHERE id=?", (mid,)).fetchone()
        d.execute("DELETE FROM banned_contacts WHERE member_id=?", (mid,))
        d.execute("INSERT INTO banned_contacts(member_id, email, phone, at, by_id) VALUES(?,?,?,?,?)",
                  (mid, (m["email"] or "").strip().lower(), _digits(m["phone"]), today, by_id))
    elif status != "banned":
        d.execute("DELETE FROM banned_contacts WHERE member_id=?", (mid,))


def _digits(phone):
    raw = "".join(ch for ch in str(phone or "") if ch.isdigit())
    return raw[-10:]


def is_banned(d, email="", phone=""):
    """True when this email or phone belongs to someone banned from the team."""
    email = (email or "").strip().lower()
    digits = _digits(phone)
    try:
        if email and d.execute("SELECT 1 FROM banned_contacts WHERE email=? LIMIT 1", (email,)).fetchone():
            return True
        if len(digits) >= 7 and d.execute("SELECT 1 FROM banned_contacts WHERE phone=? LIMIT 1", (digits,)).fetchone():
            return True
    except Exception:
        return False
    return False


def came_back(d, mid, today):
    """Going (or a check-in) makes an inactive person active again."""
    d.execute("UPDATE members SET team_status='', status_since=? WHERE id=? AND team_status='inactive'", (str(today)[:10], mid))


def run(d, today, last_run=""):
    """The daily pass. For each person, the sports they've taken part in that have a rule decide: Inactive once every
    one of them is past its days without a session (and no plan or trial covers them); Removed once every one is past
    its removal days, or on a sport's set removal date (any date between last_run and today) while they're inactive.
    Returns {"inactive": n, "removed": n, "active": n}."""
    today = dt.date.fromisoformat(str(today)[:10])
    iso = today.isoformat()
    progs = {}
    for p in d.execute("SELECT * FROM programs"):
        for name in (p["name"], p["public_name"], p["slug"]):
            if name:
                progs[_key(name)] = p
    if "swimming" not in progs and "pool-swimming" in progs:
        progs["swimming"] = progs["pool-swimming"]
    since = dt.date.fromisoformat(last_run) if last_run else today - dt.timedelta(days=1)
    counts = {"inactive": 0, "removed": 0, "active": 0}
    for m in d.execute("""SELECT * FROM members WHERE COALESCE(joined,0)=1 AND COALESCE(role,'')!='system'
            AND COALESCE(team_status,'') IN ('', 'inactive')""").fetchall():
        if exempt(d, m):
            continue
        ruled = []
        for sport, last in last_sessions(d, m["id"], iso).items():
            p = progs.get(sport)
            if p is not None and int(p["inactive_days"] or 0) > 0:
                ruled.append((p, (today - dt.date.fromisoformat(last)).days))
        if not ruled:
            continue
        status = m["team_status"] or ""
        idle = all(gap >= int(p["inactive_days"]) for p, gap in ruled) and not _covered(d, m["id"], iso)
        if not idle:
            if status == "inactive":
                set_status(d, m["id"], "", iso)
                counts["active"] += 1
            continue
        remove = False
        if all(p["remove_rule"] == "days" and int(p["remove_days"] or 0) and gap >= int(p["remove_days"]) for p, gap in ruled):
            remove = True
        elif status == "inactive" and any(p["remove_rule"] == "date" and _date_between(p["remove_date"], since, today) for p, _gap in ruled):
            remove = True
        if remove:
            set_status(d, m["id"], "removed", iso)
            counts["removed"] += 1
        elif status != "inactive":
            set_status(d, m["id"], "inactive", iso)
            counts["inactive"] += 1
    return counts


def _date_between(mmdd, since, today):
    """True when the yearly date MM-DD falls after `since` and on or before `today`."""
    try:
        month, day = map(int, str(mmdd).split("-"))
    except ValueError:
        return False
    for year in range(since.year, today.year + 1):
        try:
            when = dt.date(year, month, day)
        except ValueError:
            when = dt.date(year, month, 28)
        if since < when <= today:
            return True
    return False
