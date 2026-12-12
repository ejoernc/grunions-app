"""Start a team, approved by Regulars (D-097). Requests live in the platform database until a Regulars admin approves
one; approving creates the club (its own database file) and makes the person who asked its owner."""
import datetime as _dt
import json

SPORTS = (("water-polo", "Water polo", ("USA Water Polo", "None / self-insured")),
          ("swimming", "Swimming", ("US Masters Swimming", "None / self-insured")),
          ("open-water", "Open water", ("US Masters Swimming", "None / self-insured")),
          ("other", "Other sport", ("None / self-insured",)))


def ensure(xp):
    xp.execute("""CREATE TABLE IF NOT EXISTS club_starts(
        id INTEGER PRIMARY KEY, email TEXT NOT NULL, who TEXT NOT NULL, name TEXT NOT NULL, payload TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending', created TEXT, decided TEXT, decided_by TEXT, slug TEXT)""")
    cols = {r[1] for r in xp.execute("PRAGMA table_info(club_starts)")}
    if "setup_done" not in cols:  # additive: steps 2-3 (bring people, invite) finished
        xp.execute("ALTER TABLE club_starts ADD COLUMN setup_done INTEGER NOT NULL DEFAULT 0")


def _now():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def parse(form):
    """The Start a team form (A10 Start a team · 1 team 81:81771) → a clean payload, or ValueError."""
    name = " ".join((form.get("name") or "").split())[:60]
    if len(name) < 2:
        raise ValueError("Add your team's name.")
    picked = [s for s in SPORTS if s[0] in form.getlist("sport")]
    if not picked:
        raise ValueError("Pick at least one sport.")
    sports = []
    for slug, label, bodies in picked:
        body = form.get("body_" + slug) or bodies[0]
        sports.append({"slug": slug, "name": label, "body": body if body in bodies else bodies[0]})
    city = " ".join((form.get("city") or "").split())[:60]
    if not city:
        raise ValueError("Add your city.")
    email = (form.get("org_email") or "").strip().lower()[:120]
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Add an email where members and other clubs reach you.")
    use_site = form.get("use_regulars_site") == "1"
    website = "" if use_site else (form.get("website") or "").strip()[:120]
    return {"name": name, "sports": sports, "city": city, "org_email": email, "use_regulars_site": use_site, "website": website}


def create(xp, email, who, payload):
    ensure(xp)
    rid = xp.execute("INSERT INTO club_starts(email, who, name, payload, created) VALUES(?,?,?,?,?)",
                     (email.lower(), who, payload["name"], json.dumps(payload), _now())).lastrowid
    xp.commit()
    return rid


def get(xp, rid):
    ensure(xp)
    return xp.execute("SELECT * FROM club_starts WHERE id=?", (rid,)).fetchone()


def pending_for(xp, email):
    ensure(xp)
    return xp.execute("SELECT * FROM club_starts WHERE email=? AND status='pending' ORDER BY id DESC LIMIT 1", ((email or "").lower(),)).fetchone()


def pending(xp):
    ensure(xp)
    return xp.execute("SELECT * FROM club_starts WHERE status='pending' ORDER BY id").fetchall()


def decide(xp, rid, approved, by, slug=""):
    xp.execute("UPDATE club_starts SET status=?, decided=?, decided_by=?, slug=? WHERE id=?",
               ("approved" if approved else "declined", _now(), by, slug, rid))
    xp.commit()


def payload(row):
    return json.loads(row["payload"] or "{}")


def sport_line(p):
    return " · ".join(s["name"] for s in p.get("sports", []))


def to_set_up(xp, email):
    """The newest approved team this person started and hasn't finished setting up (steps 2-3), or None."""
    ensure(xp)
    return xp.execute("SELECT * FROM club_starts WHERE email=? AND status='approved' AND setup_done=0 AND slug<>'' ORDER BY id DESC LIMIT 1",
                      ((email or "").strip().lower(),)).fetchone()


def mark_set_up(xp, slug):
    ensure(xp)
    xp.execute("UPDATE club_starts SET setup_done=1 WHERE slug=?", (slug,))
    xp.commit()
