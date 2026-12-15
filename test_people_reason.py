"""People list (Manage › People): a Not cleared row names what blocks the person, between the status and the plan
(Figma A9 · People · Filtered 232:501: "Not cleared · Expired Nov 30"). With a sport picked, the reason is
that sport's. Run: .venv/bin/python -m pytest -q test_people_reason.py"""
import datetime as dt
import os, re, sqlite3, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB)
    try:
        cur = con.execute(q, args); con.commit(); return cur.fetchall()
    finally:
        con.close()


FAR = (A.today_pt() + dt.timedelta(days=300)).isoformat()
PAST = (A.today_pt() - dt.timedelta(days=20)).isoformat()

boss = join("Boss", "One", "boss@example.com")
for first, last, email in (("Cleo", "Clear", "cleo@example.com"), ("Sid", "Nosafe", "sid@example.com"),
                           ("Ed", "Expired", "ed@example.com"), ("Pat", "Polo", "pat@example.com")):
    join(first, last, email)
boss.get("/members")  # sets up sports and their rules


def mid(email):
    return sql("SELECT id FROM members WHERE email=?", (email,))[0][0]


def req_id(name):
    return sql("SELECT id FROM requirements WHERE name=?", (name,))[0][0]


def record(email, safesport=None):
    sql("UPDATE members SET usawp_status='verified', usawp_number='777000', usawp_valid_until=? WHERE id=?", (FAR, mid(email)))
    if safesport:
        sql("INSERT OR REPLACE INTO member_reqs(member_id, req_id, completed_on, expires_on, source) VALUES(?,?,?,?, 'manual')",
            (mid(email), req_id("SafeSport training"), "2025-01-01", safesport))


record("cleo@example.com", FAR)
record("sid@example.com")
record("ed@example.com", PAST)
record("pat@example.com", FAR)


def line(html, name):
    """Status and reason, without the plan and role that follow them."""
    found = re.search(r"<b>%s</b><small>([^<]*)</small>" % re.escape(name), html)
    assert found, name
    parts = found.group(1).split(" · ")
    return " · ".join(parts[:2] if parts[0] == "Not cleared" else parts[:1])


def test_not_cleared_rows_name_what_is_missing_or_expired():
    html = boss.get("/members").get_data(as_text=True)
    assert line(html, "Cleo Clear") == "Cleared"
    assert line(html, "Sid Nosafe") == "Not cleared · SafeSport missing"
    assert line(html, "Ed Expired") == "Not cleared · SafeSport expired %s" % A.fmt_long(PAST)


def test_the_not_cleared_filter_keeps_the_reason():
    html = boss.get("/members?clear=notcleared").get_data(as_text=True)
    assert line(html, "Sid Nosafe") == "Not cleared · SafeSport missing"
    assert "Cleo Clear" not in html


def test_a_group_requirement_with_no_date_is_named():
    sql("INSERT INTO requirements(name, applies_to, keywords, expires, active) VALUES('Medical form', 'athlete', 'medical', 1, 1)")
    try:
        html = boss.get("/members").get_data(as_text=True)
        assert line(html, "Cleo Clear") == "Not cleared · Medical form missing"
    finally:
        sql("DELETE FROM requirements WHERE name='Medical form'")
    assert line(boss.get("/members").get_data(as_text=True), "Cleo Clear") == "Cleared"


def test_with_a_sport_picked_the_row_names_that_sports_blocker():
    wp = sql("SELECT id FROM programs WHERE slug='water-polo'")[0][0]
    bg = req_id("Background screening")
    linked = sql("SELECT 1 FROM requirement_programs WHERE requirement_id=? AND program_id=?", (bg, wp))
    rule = sql("SELECT roles, everyone, enforced FROM program_rules WHERE program_id=? AND requirement_id=?", (wp, bg))
    sql("INSERT OR IGNORE INTO requirement_programs(requirement_id, program_id) VALUES(?,?)", (bg, wp))
    sql("""INSERT OR IGNORE INTO program_rules(program_id, requirement_id, roles, everyone, enforced, timing, within_days, verification, tracks_expiration)
        VALUES(?,?, '', 1, 1, 'before_first', 0, 'review', 1)""", (wp, bg))
    sql("UPDATE program_rules SET roles='', everyone=1, enforced=1 WHERE program_id=? AND requirement_id=?", (wp, bg))  # athletes too
    try:
        anyone = boss.get("/members").get_data(as_text=True)
        assert line(anyone, "Pat Polo") == "Cleared"  # background screening never blocks the club-wide line
        polo = boss.get("/members?sport=water-polo&clear=notcleared").get_data(as_text=True)
        assert line(polo, "Pat Polo") == "Not cleared · Background screening missing"
    finally:  # put the sport's own rule back as it was
        if rule:
            sql("UPDATE program_rules SET roles=?, everyone=?, enforced=? WHERE program_id=? AND requirement_id=?", (*rule[0], wp, bg))
        else:
            sql("DELETE FROM program_rules WHERE program_id=? AND requirement_id=?", (wp, bg))
        if not linked:
            sql("DELETE FROM requirement_programs WHERE program_id=? AND requirement_id=?", (wp, bg))


def test_sport_reason_names_the_sports_association_as_check_in_does():
    sql("UPDATE members SET usawp_valid_until=?, usawp_status='expired' WHERE id=?", (PAST, mid("pat@example.com")))
    try:
        polo = boss.get("/members?sport=water-polo&clear=notcleared").get_data(as_text=True)
        assert line(polo, "Pat Polo") == "Not cleared · USA Water Polo expired %s" % A.fmt_long(PAST)
    finally:
        record("pat@example.com", FAR)
