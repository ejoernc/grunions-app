"""Sport roles (D-127): who takes part in each sport, tied to club roles (D-078) rather than a second system.

- Coach: a member with coach access who coaches that sport (program_coaches).
- Player / Athlete: everyone else in that sport. The word comes from the sport.
- Any other role (Referee, Umpire, or the club's own like Kayak escort) is given to a person per sport here.
  Referee is the one that already existed: it stays in program_referees (Manage › Club › sport › Referees), so the
  referee list, referee requirements and People › Referees keep working unchanged.

Regulars sets each sport's default extra roles (DEFAULTS, later edited on Platform › Sports); a club can add its own
(club_sport_roles). Assignments live in member_sport_roles. Additive tables only; nothing existing changes."""

# Sport name (lowercase, from the club's sport or its family) -> (participant word, default extra roles).
DEFAULTS = {
    "volleyball": ("Player", ("Referee",)),
    "beach volleyball": ("Player", ("Referee",)),
    "water polo": ("Athlete", ("Referee",)),
    "dodgeball": ("Player", ("Referee",)),
    "kickball": ("Player", ("Umpire",)),
    "soccer": ("Player", ("Referee",)),
    "futsal & small-sided soccer": ("Player", ("Referee",)),
    "basketball": ("Player", ("Referee",)),
    "baseball and softball": ("Player", ("Umpire",)),
    "slow-pitch softball": ("Player", ("Umpire",)),
    "flag football": ("Player", ("Referee",)),
    "rugby sevens": ("Player", ("Referee",)),
    "ice hockey": ("Player", ("Referee",)),
    "pickleball": ("Player", ()),
    "tennis": ("Player", ()),
    "ultimate frisbee": ("Player", ()),
}
FALLBACK = ("Athlete", ())


def ensure(d):
    d.execute("CREATE TABLE IF NOT EXISTS program_referees(program_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(program_id, member_id))")  # same as leaders.ensure
    d.execute("""CREATE TABLE IF NOT EXISTS club_sport_roles(
        id INTEGER PRIMARY KEY, program_id INTEGER NOT NULL, name TEXT NOT NULL, sort INTEGER NOT NULL DEFAULT 0,
        UNIQUE(program_id, name))""")
    d.execute("""CREATE TABLE IF NOT EXISTS member_sport_roles(
        member_id INTEGER NOT NULL, program_id INTEGER NOT NULL, role TEXT NOT NULL,
        PRIMARY KEY(member_id, program_id, role))""")


def _default(names):
    for n in names:
        hit = DEFAULTS.get((n or "").strip().lower())
        if hit: return hit
    return FALLBACK


def sport_roles(d, program):
    """(participant word, extra role names) for one club sport: Regulars' defaults first, then the club's own."""
    family = ""
    try:
        row = d.execute("SELECT name FROM sport_families WHERE id=?", (program["family_id"],)).fetchone()
        family = row["name"] if row else ""
    except Exception:
        family = ""
    word, extras = _default((program["name"], family))
    names = list(extras)
    if REFEREE not in names and _has_referees(d, program["id"]):
        names.append(REFEREE)  # the sport already has referees: keep showing them
    own = [r["name"] for r in d.execute("SELECT name FROM club_sport_roles WHERE program_id=? ORDER BY sort, id", (program["id"],))]
    return word, names + [n for n in own if n not in names]


REFEREE = "Referee"


def _has_referees(d, program_id):
    try:
        return bool(d.execute("SELECT 1 FROM program_referees WHERE program_id=? LIMIT 1", (program_id,)).fetchone())
    except Exception:
        return False


def held(d, member_id):
    """{program_id: set of extra role names} this person holds."""
    out = {}
    for r in d.execute("SELECT program_id, role FROM member_sport_roles WHERE member_id=?", (member_id,)):
        out.setdefault(r["program_id"], set()).add(r["role"])
    try:
        for r in d.execute("SELECT program_id FROM program_referees WHERE member_id=?", (member_id,)):
            out.setdefault(r["program_id"], set()).add(REFEREE)
    except Exception:
        pass
    return out


def set_role(d, member_id, program, role, on):
    """Give or take one extra role in one sport. Only that sport's roles can be set.
    Returns True when someone became a referee, so the caller also puts them on the club referee list (add_referee),
    the same as adding them in Manage › Club › sport › Referees."""
    _, names = sport_roles(d, program)
    if role not in names:
        raise ValueError("That role isn't one of %s's roles." % program["name"])
    if role == REFEREE:
        if on:
            d.execute("INSERT OR IGNORE INTO program_referees(program_id, member_id) VALUES(?,?)", (program["id"], member_id))
            return True
        d.execute("DELETE FROM program_referees WHERE program_id=? AND member_id=?", (program["id"], member_id))
        return False
    if on:
        d.execute("INSERT OR IGNORE INTO member_sport_roles(member_id, program_id, role) VALUES(?,?,?)", (member_id, program["id"], role))
    else:
        d.execute("DELETE FROM member_sport_roles WHERE member_id=? AND program_id=? AND role=?", (member_id, program["id"], role))
    return False


def for_member(d, m, programs, coaching):
    """Drawer · Roles: one entry per sport with the person's roles there.
    coaching = program ids this person coaches. A coach who coaches the sport is its Coach; anyone else takes part."""
    is_coach = (m["role"] or "") == "coach"
    mine = held(d, m["id"])
    out = []
    for p in programs:
        word, names = sport_roles(d, p)
        coaches = is_coach and p["id"] in coaching
        have = mine.get(p["id"], set())
        labels = ["Coach" if coaches else word] + [n for n in names if n in have]
        out.append({"id": p["id"], "slug": p["slug"], "name": p["name"], "word": word, "coaches": coaches,
                    "summary": " · ".join(labels), "extras": [{"name": n, "on": n in have} for n in names]})
    return out
