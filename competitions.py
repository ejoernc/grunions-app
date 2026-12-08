"""Competitions: tournaments and leagues any club can host (D-013, Figma App A11 · Competitions).

Setup has five steps (basics · sports & divisions · format & simple scoring · registration · review); a published
competition has a workspace for its organizer (overview, teams, schedule, fit planner, standings, results,
registration charges) and a public page for everyone else (about, schedule, standings, join).

Additive tables only (CREATE TABLE IF NOT EXISTS); nothing here rewrites rows on boot. Registrations write to the
`charges` ledger (reason 'competition'), the one ledger the pricing spec describes (docs/features/pricing-and-payments.md).
"""
import datetime as dt
import json
import re

STEPS = ("basics", "sports", "format", "registration", "review")
STEP_NEXT = {"basics": "Next: sports", "sports": "Next: format", "format": "Next: registration", "registration": "Next: review"}

# Step 2 chips. Team sports get divisions; swimming gets events · genders · relays (D-031).
SPORTS = (("water-polo", "Water polo"), ("swimming", "Swimming"), ("open-water", "Open water"), ("other", "Other sport"))
TEAM_SPORTS = ("water-polo", "open-water", "other")  # sports set up with divisions (swimming uses events)
GOVERNING = {"water-polo": "USA Water Polo", "swimming": "US Masters Swimming", "open-water": "US Masters Swimming"}

SWIM_EVENTS = ("50 free", "100 free", "200 free", "400 free", "800 free", "1500 free", "50 back", "100 back", "200 back",
               "50 breast", "100 breast", "200 breast", "50 fly", "100 fly", "200 fly", "100 IM", "200 IM", "400 IM")
SWIM_GENDERS = ("Women", "Men")
SWIM_RELAYS = ("200 free relay", "400 free relay", "800 free relay", "200 medley relay", "400 medley relay",
               "Mixed 200 free relay", "Mixed 200 medley relay")

FORMATS = (("rr", "Round robin"), ("bracket", "Bracket"), ("both", "Both"))
FORMAT_LINE = {"rr": "Round robin", "bracket": "Bracket", "both": "Round robin → bracket"}
GAME_LENGTHS = (("4x7", "4 × 7 min", 28), ("4x8", "4 × 8 min", 32), ("4x6", "4 × 6 min", 24), ("2x20", "2 × 20 min", 40),
                ("2x15", "2 × 15 min", 30))
BREAKS = ((5, "5 min"), (10, "10 min"), (15, "15 min"), (20, "20 min"))

TONES = ("mango", "sky", "lavender", "aqua", "bubblegum", "sun", "tangerine", "sage", "cobalt", "grape")


def ensure(d):
    d.execute("""CREATE TABLE IF NOT EXISTS competitions(id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT 'tournament', host_mode TEXT NOT NULL DEFAULT 'self', host_org TEXT NOT NULL DEFAULT '',
        venue TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '', starts TEXT NOT NULL DEFAULT '', ends TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'draft', step INTEGER NOT NULL DEFAULT 1, format TEXT NOT NULL DEFAULT 'rr',
        game_length TEXT NOT NULL DEFAULT '4x7', break_min INTEGER NOT NULL DEFAULT 10, scoring TEXT NOT NULL DEFAULT 'simple',
        win_pts INTEGER NOT NULL DEFAULT 3, tie_pts INTEGER NOT NULL DEFAULT 1, loss_pts INTEGER NOT NULL DEFAULT 0,
        fee_mode TEXT NOT NULL DEFAULT 'team', base_fee_cents INTEGER NOT NULL DEFAULT 0, require_insurance INTEGER NOT NULL DEFAULT 1,
        tone TEXT NOT NULL DEFAULT 'mango', created_by INTEGER, created_at TEXT, published_at TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_sports(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        sport TEXT NOT NULL, name TEXT NOT NULL, events TEXT NOT NULL DEFAULT '[]', genders TEXT NOT NULL DEFAULT '[]',
        relays TEXT NOT NULL DEFAULT '[]', UNIQUE(competition_id, sport))""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_divisions(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        sport TEXT NOT NULL, name TEXT NOT NULL, spots INTEGER NOT NULL DEFAULT 4, ord INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_windows(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        name TEXT NOT NULL, until TEXT NOT NULL DEFAULT '', fee_cents INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_addons(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        name TEXT NOT NULL, fee_cents INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_teams(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        division_id INTEGER, name TEXT NOT NULL, captain_id INTEGER, is_host INTEGER NOT NULL DEFAULT 0,
        fee_cents INTEGER NOT NULL DEFAULT 0, window TEXT NOT NULL DEFAULT '', created_at TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_players(team_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
        joined_at TEXT, PRIMARY KEY(team_id, member_id))""")
    d.execute("""CREATE TABLE IF NOT EXISTS competition_games(id INTEGER PRIMARY KEY, competition_id INTEGER NOT NULL,
        division_id INTEGER, home_id INTEGER NOT NULL, away_id INTEGER NOT NULL, pool TEXT NOT NULL DEFAULT '',
        day TEXT NOT NULL DEFAULT '', start TEXT NOT NULL DEFAULT '', home_score INTEGER, away_score INTEGER,
        final INTEGER NOT NULL DEFAULT 0, updated_at TEXT)""")
    # The charges ledger (pricing spec): one row per thing someone owes. Competitions write reason 'competition'.
    d.execute("""CREATE TABLE IF NOT EXISTS charges(id INTEGER PRIMARY KEY, member_id INTEGER, plan_id INTEGER, event_ref TEXT,
        amount_cents INTEGER NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT '', label TEXT NOT NULL DEFAULT '',
        due_date TEXT, status TEXT NOT NULL DEFAULT 'owed', paid_how TEXT, by_id INTEGER, at TEXT, settled_at TEXT)""")
    d.commit()


# ---------- reading ----------

def get(d, cid):
    try:
        return d.execute("SELECT * FROM competitions WHERE id=?", (int(cid),)).fetchone()
    except (TypeError, ValueError):
        return None


def sports_of(d, cid):
    return d.execute("SELECT * FROM competition_sports WHERE competition_id=? ORDER BY id", (cid,)).fetchall()


def divisions(d, cid, sport=None):
    if sport:
        return d.execute("SELECT * FROM competition_divisions WHERE competition_id=? AND sport=? ORDER BY ord, id", (cid, sport)).fetchall()
    return d.execute("SELECT * FROM competition_divisions WHERE competition_id=? ORDER BY ord, id", (cid,)).fetchall()


def windows(d, cid):
    return d.execute("SELECT * FROM competition_windows WHERE competition_id=? ORDER BY CASE WHEN until='' THEN 1 ELSE 0 END, until, id", (cid,)).fetchall()


def addons(d, cid):
    return d.execute("SELECT * FROM competition_addons WHERE competition_id=? ORDER BY id", (cid,)).fetchall()


def teams(d, cid, division_id=None):
    q = "SELECT * FROM competition_teams WHERE competition_id=?" + (" AND division_id=?" if division_id else "") + " ORDER BY is_host DESC, name"
    return d.execute(q, (cid, division_id) if division_id else (cid,)).fetchall()


def team_members(d, team):
    """Captain first, then players who joined the team. Member rows."""
    ids = ([team["captain_id"]] if team["captain_id"] else []) + [r[0] for r in d.execute(
        "SELECT member_id FROM competition_players WHERE team_id=? ORDER BY joined_at", (team["id"],)) if r[0] != team["captain_id"]]
    rows = []
    for mid in ids:
        r = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        if r: rows.append(r)
    return rows


def my_team(d, cid, member_id):
    return d.execute("""SELECT t.* FROM competition_teams t WHERE t.competition_id=? AND (t.captain_id=? OR EXISTS(
        SELECT 1 FROM competition_players p WHERE p.team_id=t.id AND p.member_id=?)) ORDER BY t.id LIMIT 1""", (cid, member_id, member_id)).fetchone()


def games(d, cid, division_id=None):
    q = "SELECT * FROM competition_games WHERE competition_id=?" + (" AND division_id=?" if division_id else "") + " ORDER BY day, start, pool, id"
    return d.execute(q, (cid, division_id) if division_id else (cid,)).fetchall()


def team_names(d, cid):
    return {r["id"]: r["name"] for r in d.execute("SELECT id, name FROM competition_teams WHERE competition_id=?", (cid,))}


def hosting(d, member_id):
    return d.execute("SELECT * FROM competitions WHERE created_by=? ORDER BY CASE status WHEN 'draft' THEN 1 ELSE 0 END, starts, id", (member_id,)).fetchall()


def playing(d, member_id):
    return d.execute("""SELECT c.*, t.name AS team_name, t.id AS team_id FROM competitions c JOIN competition_teams t ON t.competition_id=c.id
        WHERE c.status!='draft' AND c.created_by IS NOT ? AND (t.captain_id=? OR EXISTS(SELECT 1 FROM competition_players p WHERE p.team_id=t.id AND p.member_id=?))
        GROUP BY c.id ORDER BY c.starts""", (member_id, member_id, member_id)).fetchall()


def open_to_join(d, member_id, today):
    """Published competitions with registration open that this person isn't playing in or organizing."""
    out = []
    for c in d.execute("SELECT * FROM competitions WHERE status='live' AND created_by IS NOT ? ORDER BY starts", (member_id,)).fetchall():
        if not my_team(d, c["id"], member_id) and registration_open(d, c, today):
            out.append(c)
    return out


# ---------- money and dates ----------

def money(cents):
    cents = int(cents or 0)
    return ("$%d" % (cents // 100)) if cents % 100 == 0 else ("$%.2f" % (cents / 100.0))


def cents(raw):
    """'$400 per team' → 40000. Empty or unreadable → None."""
    m = re.search(r"\d[\d,]*(?:\.\d{1,2})?", str(raw or ""))
    if not m:
        return None
    return int(round(float(m.group(0).replace(",", "")) * 100))


def day(iso):
    try:
        return dt.date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def short(iso):
    """'Mar 14'."""
    x = day(iso)
    return "%s %d" % (x.strftime("%b"), x.day) if x else ""


def weekday_short(iso):
    """'Sat, Mar 14'."""
    x = day(iso)
    return "%s, %s %d" % (x.strftime("%a"), x.strftime("%b"), x.day) if x else ""


def span(a, b):
    """'Mar 14–15', 'Feb 28 – Mar 1', 'Mar 14'."""
    x, y = day(a), day(b)
    if not x:
        return ""
    if not y or y == x:
        return short(a)
    if x.month == y.month:
        return "%s %d–%d" % (x.strftime("%b"), x.day, y.day)
    return "%s – %s" % (short(a), short(b))


def when_line(c):
    """'Sat–Sun, Mar 14–15' (Info block WHEN)."""
    x, y = day(c["starts"]), day(c["ends"])
    if not x:
        return ""
    if not y or y == x:
        return weekday_short(c["starts"])
    return "%s–%s, %s" % (x.strftime("%a"), y.strftime("%a"), span(c["starts"], c["ends"]))


def clock(hhmm):
    try:
        h, m = [int(v) for v in str(hhmm)[:5].split(":")]
    except ValueError:
        return ""
    return "%d:%02d %s" % ((h - 1) % 12 + 1, m, "AM" if h < 12 else "PM")


def game_length(c):
    for key, label, minutes in GAME_LENGTHS:
        if key == c["game_length"]:
            return label, minutes
    return GAME_LENGTHS[0][1], GAME_LENGTHS[0][2]


# ---------- registration ----------

def capacity(d, cid):
    return sum(int(r["spots"] or 0) for r in divisions(d, cid))


def closes_on(d, c):
    """Registration closes after the last window's date (or the day before the competition starts)."""
    ends = [w["until"] for w in windows(d, c["id"]) if w["until"]]
    if ends:
        return max(ends)
    x = day(c["starts"])
    return (x - dt.timedelta(days=1)).isoformat() if x else ""


def registration_open(d, c, today):
    if c["status"] != "live":
        return False
    close = closes_on(d, c)
    if close and today.isoformat() > close:
        return False
    cap = capacity(d, c["id"])
    return not cap or len(teams(d, c["id"])) < cap


def fee_today(d, c, today):
    """(cents, window name): the first window still open today, else the base fee."""
    for w in windows(d, c["id"]):
        if w["until"] and today.isoformat() <= w["until"]:
            return int(w["fee_cents"]), w["name"]
    return int(c["base_fee_cents"] or 0), ""


def per(c):
    return "team" if c["fee_mode"] == "team" else "player"


def register_team(d, c, member, name, division_id, today, now):
    """Captain registers a team: the team row, the captain as its first player, and an owed charge."""
    fee, window = fee_today(d, c, today)
    tid = d.execute("""INSERT INTO competition_teams(competition_id, division_id, name, captain_id, fee_cents, window, created_at)
        VALUES(?,?,?,?,?,?,?)""", (c["id"], division_id, name, member["id"], fee, window, now)).lastrowid
    d.execute("INSERT OR IGNORE INTO competition_players(team_id, member_id, joined_at) VALUES(?,?,?)", (tid, member["id"], now))
    if fee:
        d.execute("""INSERT INTO charges(member_id, event_ref, amount_cents, reason, label, due_date, status, at)
            VALUES(?,?,?,?,?,?,'owed',?)""", (member["id"], "competition:%d:team:%d" % (c["id"], tid), fee, "competition",
                                               "%s · %s fee" % (c["name"], per(c)), closes_on(d, c) or None, now))
    d.commit()
    return tid


def join_team(d, c, member, team_id, today, now):
    t = d.execute("SELECT * FROM competition_teams WHERE id=? AND competition_id=?", (team_id, c["id"])).fetchone()
    if not t:
        return None
    d.execute("INSERT OR IGNORE INTO competition_players(team_id, member_id, joined_at) VALUES(?,?,?)", (t["id"], member["id"], now))
    if c["fee_mode"] == "player":
        fee, _ = fee_today(d, c, today)
        if fee and not d.execute("SELECT 1 FROM charges WHERE event_ref=? AND member_id=?", ("competition:%d:player:%d" % (c["id"], t["id"]), member["id"])).fetchone():
            d.execute("""INSERT INTO charges(member_id, event_ref, amount_cents, reason, label, due_date, status, at)
                VALUES(?,?,?,?,?,?,'owed',?)""", (member["id"], "competition:%d:player:%d" % (c["id"], t["id"]), fee, "competition",
                                                   "%s · player fee" % c["name"], closes_on(d, c) or None, now))
    d.commit()
    return t["id"]


def team_charges(d, c, team):
    return d.execute("SELECT * FROM charges WHERE reason='competition' AND event_ref LIKE ? ORDER BY id",
                     ("competition:%d:%%:%d" % (c["id"], team["id"]),)).fetchall()


def team_paid(d, c, team):
    """Host teams don't pay. A team is paid when it has charges and none is still owed."""
    if team["is_host"]:
        return True
    rows = team_charges(d, c, team)
    return bool(rows) and not any(r["status"] == "owed" for r in rows)


def team_owed(d, c, team):
    return sum(int(r["amount_cents"]) for r in team_charges(d, c, team) if r["status"] == "owed")


def mark_paid(d, c, team, by_id, now):
    d.execute("UPDATE charges SET status='paid', paid_how='by hand', by_id=?, settled_at=? WHERE reason='competition' AND event_ref LIKE ? AND status='owed'",
              (by_id, now, "competition:%d:%%:%d" % (c["id"], team["id"])))
    d.commit()


# ---------- setup ----------

def create(d, member_id, form, now):
    cid = d.execute("INSERT INTO competitions(created_by, created_at, tone) VALUES(?,?,?)",
                    (member_id, now, TONES[(member_id or 0) % len(TONES)])).lastrowid
    save_basics(d, cid, form)
    return cid


def basics_errors(form):
    errs = {}
    if not (form.get("name") or "").strip():
        errs["name"] = "Give it a name"
    if not day(form.get("starts")):
        errs["starts"] = "Pick a start date"
    if day(form.get("starts")) and day(form.get("ends")) and day(form.get("ends")) < day(form.get("starts")):
        errs["ends"] = "Ends on or after the start"
    return errs


def save_basics(d, cid, form):
    kind = form.get("kind") if form.get("kind") in ("tournament", "league") else "tournament"
    host = form.get("host_mode") if form.get("host_mode") in ("self", "org") else "self"
    starts = (form.get("starts") or "")[:10]
    ends = (form.get("ends") or "")[:10] or starts
    d.execute("""UPDATE competitions SET name=?, kind=?, host_mode=?, host_org=?, venue=?, city=?, starts=?, ends=? WHERE id=?""",
              ((form.get("name") or "").strip()[:120], kind, host, (form.get("host_org") or "").strip()[:120] if host == "org" else "",
               (form.get("venue") or "").strip()[:160], (form.get("city") or "").strip()[:80], starts, ends, cid))
    d.commit()


def set_sports(d, cid, keys):
    keys = [k for k, _ in SPORTS if k in keys]
    for k, label in SPORTS:
        if k in keys:
            if not d.execute("SELECT 1 FROM competition_sports WHERE competition_id=? AND sport=?", (cid, k)).fetchone():
                ev = json.dumps(list(SWIM_EVENTS)) if k == "swimming" else "[]"
                gd = json.dumps(list(SWIM_GENDERS)) if k == "swimming" else "[]"
                d.execute("INSERT INTO competition_sports(competition_id, sport, name, events, genders) VALUES(?,?,?,?,?)", (cid, k, label, ev, gd))
                if k in TEAM_SPORTS and not divisions(d, cid, k):
                    d.execute("INSERT INTO competition_divisions(competition_id, sport, name, spots) VALUES(?,?,?,?)", (cid, k, "Open", 4))
        else:
            # Unpicking a sport removes its setup only while nobody has registered for it.
            divs = [r["id"] for r in divisions(d, cid, k)]
            if not any(d.execute("SELECT 1 FROM competition_teams WHERE division_id=?", (x,)).fetchone() for x in divs):
                d.execute("DELETE FROM competition_sports WHERE competition_id=? AND sport=?", (cid, k))
                d.execute("DELETE FROM competition_divisions WHERE competition_id=? AND sport=?", (cid, k))
    d.commit()


def sport_row(d, cid, sport):
    return d.execute("SELECT * FROM competition_sports WHERE competition_id=? AND sport=?", (cid, sport)).fetchone()


def picks(row, field):
    try:
        return [x for x in json.loads(row[field] or "[]") if isinstance(x, str)]
    except (ValueError, TypeError):
        return []


def save_swimming(d, cid, events, genders, relays):
    d.execute("UPDATE competition_sports SET events=?, genders=?, relays=? WHERE competition_id=? AND sport='swimming'",
              (json.dumps([e for e in SWIM_EVENTS if e in events]), json.dumps([g for g in SWIM_GENDERS if g in genders]),
               json.dumps([r for r in SWIM_RELAYS if r in relays]), cid))
    d.commit()


def swim_events_line(row):
    ev = picks(row, "events")
    if not ev:
        return "None selected"
    strokes = []
    for s in ("free", "back", "breast", "fly", "IM"):
        if any(e.endswith(" " + s) for e in ev):
            strokes.append(s)
    return "%d selected · %s" % (len(ev), ", ".join(strokes))


def swim_relays_line(row):
    rl = picks(row, "relays")
    if not rl:
        return "None selected"
    kinds = []
    if any("free" in r for r in rl): kinds.append("free")
    if any("medley" in r for r in rl): kinds.append("medley")
    line = "%d selected · %s" % (len(rl), " and ".join(kinds))
    return line + (", plus mixed" if any(r.startswith("Mixed") for r in rl) else "")


def division_line(c, div):
    return "%s · %d teams" % (FORMAT_LINE.get(c["format"], "Round robin"), int(div["spots"] or 0))


def save_format(d, cid, form):
    fmt = form.get("format") if form.get("format") in dict(FORMATS) else "rr"
    gl = form.get("game_length") if form.get("game_length") in [g[0] for g in GAME_LENGTHS] else "4x7"
    try:
        br = int(form.get("break_min") or 10)
    except ValueError:
        br = 10
    scoring = "custom" if form.get("scoring") == "custom" else "simple"
    pts = [3, 1, 0]
    if scoring == "custom":
        for i, k in enumerate(("win_pts", "tie_pts", "loss_pts")):
            try: pts[i] = max(0, min(10, int(form.get(k))))
            except (TypeError, ValueError): pass
    d.execute("UPDATE competitions SET format=?, game_length=?, break_min=?, scoring=?, win_pts=?, tie_pts=?, loss_pts=? WHERE id=?",
              (fmt, gl, br if br in dict(BREAKS) else 10, scoring, pts[0], pts[1], pts[2], cid))
    d.commit()


def save_registration(d, cid, form):
    mode = "player" if form.get("fee_mode") == "player" else "team"
    fee = cents(form.get("base_fee"))
    d.execute("UPDATE competitions SET fee_mode=?, base_fee_cents=?, require_insurance=? WHERE id=?",
              (mode, fee if fee is not None else 0, 1 if form.get("require_insurance") else 0, cid))
    d.commit()


def review(d, c):
    """(rows, problems). rows = [(step, title, subtitle, fix)]; problems = sentences for the callout."""
    sp = sports_of(d, c["id"])
    divs = divisions(d, c["id"])
    problems, fixes = [], {}
    if not c["name"] or not day(c["starts"]):
        problems.append("Add a name and dates.")
        fixes["basics"] = "Name or dates missing"
    if not sp:
        problems.append("Pick at least one sport.")
        fixes["sports"] = "No sports"
    for s in sp:
        if s["sport"] == "swimming" and not picks(s, "events"):
            problems.append("Swimming has no events.")
            fixes["sports"] = "Swimming · no events"
        if s["sport"] in TEAM_SPORTS and not divisions(d, c["id"], s["sport"]):
            problems.append("%s has no divisions." % s["name"])
            fixes.setdefault("sports", "%s · no divisions" % s["name"])
    for v in divs:
        if int(v["spots"] or 0) < 2:
            problems.append("The %s division needs at least 2 teams’ spots." % v["name"])
            fixes["format"] = "%s · fewer than 2 spots" % v["name"]
    names = []
    for s in sp:
        n = len(divisions(d, c["id"], s["sport"]))
        names.append("%s (%d divisions)" % (s["name"], n) if n > 1 else s["name"])
    nwin = len(windows(d, c["id"]))
    rows = [("basics", "Basics", " · ".join(x for x in (span(c["starts"], c["ends"]), c["venue"]) if x) or "Name and dates"),
            ("sports", "Sports", ", ".join(names) or "No sports yet"),
            ("format", "Format", FORMAT_LINE.get(c["format"], "Round robin")),
            ("registration", "Registration", "%s per %s%s" % (money(c["base_fee_cents"]), per(c),
                                                             (" · %d window%s" % (nwin, "" if nwin == 1 else "s")) if nwin else ""))]
    return [(k, t, fixes.get(k, s), k in fixes) for k, t, s in rows], problems


# ---------- schedule ----------

def round_robin_pairs(team_ids):
    """Circle method: rounds of pairs, every team plays every other once."""
    ids = list(team_ids)
    if len(ids) % 2:
        ids.append(None)
    n = len(ids)
    rounds = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = ids[i], ids[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b) if r % 2 == 0 else (b, a))
        rounds.append(pairs)
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    return rounds


def fit(team_ids, start, end, pools, slot_minutes):
    """Place a round robin into time slots across pools. First try never to have a team play two slots in a row
    (a pool can sit out a slot); only if the window is too short, allow back to back.
    Returns (placed [(home, away, pool, 'HH:MM')], total games, back_to_back)."""
    order = [p for rnd in round_robin_pairs(team_ids) for p in rnd]
    total = len(order)
    try:
        sh, sm = [int(x) for x in start.split(":")]
        eh, em = [int(x) for x in end.split(":")]
    except (ValueError, AttributeError):
        return [], total, False
    pools = [p for p in pools if p] or ["Pool A"]
    t0, stop = sh * 60 + sm, eh * 60 + em
    nslots = max(0, (stop - t0) // slot_minutes) if slot_minutes > 0 else 0

    def run(strict):
        pairs, placed, last_slot, b2b = list(order), [], {}, False
        for k in range(nslots):
            if not pairs:
                break
            busy, here = set(), []
            # Longest-rested teams first; keep round order otherwise.
            ranked = sorted(pairs, key=lambda p: (max(last_slot.get(p[0], -9), last_slot.get(p[1], -9)), order.index(p)))
            for p in ranked:
                if len(here) >= len(pools):
                    break
                if p[0] in busy or p[1] in busy:
                    continue
                again = last_slot.get(p[0]) == k - 1 or last_slot.get(p[1]) == k - 1
                if again and strict:
                    continue
                b2b = b2b or again
                here.append(p); busy.update(p)
            for i, (a, b) in enumerate(here):
                t = t0 + k * slot_minutes
                placed.append((a, b, pools[i], "%02d:%02d" % (t // 60, t % 60)))
                last_slot[a] = last_slot[b] = k
                pairs.remove((a, b))
        return placed, b2b

    placed, b2b = run(True)
    if len(placed) < total:
        loose, b2 = run(False)
        if len(loose) > len(placed):
            placed, b2b = loose, b2
    return placed, total, b2b


def standings(d, c, division_id):
    rows = {t["id"]: {"team": t, "w": 0, "l": 0, "t": 0, "gf": 0, "ga": 0} for t in teams(d, c["id"], division_id)}
    for g in games(d, c["id"], division_id):
        if not g["final"] or g["home_score"] is None or g["away_score"] is None:
            continue
        for me_, them, mine, theirs in ((g["home_id"], g["away_id"], g["home_score"], g["away_score"]),
                                        (g["away_id"], g["home_id"], g["away_score"], g["home_score"])):
            if me_ not in rows:
                continue
            r = rows[me_]
            r["gf"] += mine; r["ga"] += theirs
            if mine > theirs: r["w"] += 1
            elif mine < theirs: r["l"] += 1
            else: r["t"] += 1
    out = []
    for r in rows.values():
        r["pts"] = r["w"] * c["win_pts"] + r["t"] * c["tie_pts"] + r["l"] * c["loss_pts"]
        r["gd"] = r["gf"] - r["ga"]
        out.append(r)
    out.sort(key=lambda r: (-r["pts"], -r["gd"], -r["gf"], r["team"]["name"]))
    return out


def record_line(r):
    wl = "%d–%d" % (r["w"], r["l"]) + (("–%d" % r["t"]) if r["t"] else "")
    gd = ("+%d" % r["gd"]) if r["gd"] > 0 else (("−%d" % -r["gd"]) if r["gd"] < 0 else "0")
    return "%s · %d pts · %s" % (wl, r["pts"], gd)


def save_result(d, game_id, home, away, final, now):
    d.execute("UPDATE competition_games SET home_score=?, away_score=?, final=?, updated_at=? WHERE id=?",
              (home, away, 1 if final else 0, now, game_id))
    d.commit()
