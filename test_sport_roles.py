"""D-127: sport roles tie to club roles. The People drawer lists each sport with the person's roles there:
Coach comes from coach access plus coaching that sport, everyone else takes part (Player / Athlete, from the sport),
and other roles (Referee, the club's own) are given per person per sport."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "roleadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin
import sportroles


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        sportroles.ensure(d)
        fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        if not fam:
            d.execute("INSERT INTO sport_families(slug, name) VALUES('team','Team sports')")
            fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        for slug, name in (("volleyball", "Volleyball"), ("running", "Running")):
            d.execute("INSERT OR IGNORE INTO programs(family_id, slug, name, public_name, active) VALUES(?,?,?,?,1)", (fam[0], slug, name, name))
        d.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES('Ad','Min','roleadmin@example.com','athlete',1,1)")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Jane','Doe','jane@example.com','athlete',1)")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Cy','Coach','cy@example.com','coach',1)")
        d.commit()
        ids = {r["email"]: r["id"] for r in d.execute("SELECT id, email FROM members")}
        progs = {r["slug"]: r for r in d.execute("SELECT * FROM programs")}
        return ids, progs


IDS, PROGS = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _csrf(c):
    return re.search(r'name=csrf value="([^"]+)"', c.get("/notifications").get_data(as_text=True)).group(1)


def test_defaults_come_from_the_sport_and_the_club_adds_its_own():
    with A.app.app_context():
        d = A.db()
        assert sportroles.sport_roles(d, PROGS["volleyball"]) == ("Player", ["Referee"])
        assert sportroles.sport_roles(d, PROGS["running"]) == ("Athlete", [])  # no defaults: everyone takes part
        d.execute("INSERT INTO club_sport_roles(program_id, name) VALUES(?, 'Pacer')", (PROGS["running"]["id"],))
        d.commit()
        assert sportroles.sport_roles(d, PROGS["running"]) == ("Athlete", ["Pacer"])


def _sheet(c, mid):
    return c.get("/chat/person/%d?sheet=1" % mid).get_data(as_text=True)


def test_person_sheet_lists_club_role_then_each_sport():
    admin = _as(IDS["roleadmin@example.com"])
    html = _sheet(admin, IDS["jane@example.com"])
    group = html.split("<p class=rg-day>Roles</p>", 1)[1].split("</section>", 1)[0]
    assert group.index("Club role") < group.index("Running") < group.index("Volleyball")  # sports by name
    assert html.index("<p class=rg-day>Membership</p>") < html.index("<p class=rg-day>Roles</p>") < html.index("<p class=rg-day>Season</p>")
    assert 'href="/members/%d/sports/volleyball" data-push' % IDS["jane@example.com"] in html


def test_coaches_see_no_roles_group():
    cy = _as(IDS["cy@example.com"])
    assert "Club role" not in _sheet(cy, IDS["jane@example.com"])


def test_sport_view_saves_referee_into_the_existing_referees():
    admin = _as(IDS["roleadmin@example.com"])
    jane = IDS["jane@example.com"]
    view = admin.get("/members/%d/sports/volleyball?sheet=1" % jane).get_data(as_text=True)
    assert "Roles in Volleyball" in view and "From their club role" in view and "Needs coach access" in view
    assert 'name="role" value="Referee"' in view and "data-sheet-back>Back</button>" in view
    r = admin.post("/members/%d/sports/volleyball" % jane, data={"csrf": _csrf(admin), "role": "Referee", "back": "/members"})
    assert r.status_code == 302
    with A.app.app_context():
        d = A.db()
        assert sportroles.held(d, jane) == {PROGS["volleyball"]["id"]: {"Referee"}}
        # Referee is the existing per-sport referee: Manage › Club › Volleyball › Referees and the club referee list
        assert d.execute("SELECT 1 FROM program_referees WHERE program_id=? AND member_id=?", (PROGS["volleyball"]["id"], jane)).fetchone()
        assert d.execute("SELECT 1 FROM referee_list WHERE member_id=?", (jane,)).fetchone()
    assert "Player · Referee" in _sheet(admin, jane)
    admin.post("/members/%d/sports/volleyball" % jane, data={"csrf": _csrf(admin), "back": "/members"})  # nothing ticked
    with A.app.app_context():
        assert sportroles.held(A.db(), jane) == {}


def test_only_that_sports_roles_can_be_given():
    admin = _as(IDS["roleadmin@example.com"])
    jane = IDS["jane@example.com"]
    admin.post("/members/%d/sports/running" % jane, data={"csrf": _csrf(admin), "role": "Referee", "back": "/members"})
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM program_referees WHERE member_id=?", (jane,)).fetchone()


def test_coach_comes_from_coach_access_and_coaching_the_sport():
    admin = _as(IDS["roleadmin@example.com"])
    cy = IDS["cy@example.com"]
    view = admin.get("/members/%d/sports/volleyball?sheet=1" % cy).get_data(as_text=True)
    assert "off: they take part as Player" in view
    admin.post("/members/%d/sports/volleyball" % cy, data={"csrf": _csrf(admin), "coach": "1", "back": "/members"})
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM program_coaches WHERE program_id=? AND member_id=?", (PROGS["volleyball"]["id"], cy)).fetchone()
    html = _sheet(admin, cy)
    assert "Coach</small>" in html.split("Volleyball", 1)[1][:200] or ">Coach<" in html


def test_a_clubs_own_role_is_given_per_person():
    admin = _as(IDS["roleadmin@example.com"])
    jane = IDS["jane@example.com"]
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT OR IGNORE INTO club_sport_roles(program_id, name) VALUES(?, 'Pacer')", (PROGS["running"]["id"],))
        d.commit()
    admin.post("/members/%d/sports/running" % jane, data={"csrf": _csrf(admin), "role": "Pacer", "back": "/members"})
    assert "Athlete · Pacer" in _sheet(admin, jane)


def test_members_cant_open_or_set_roles():
    jane = _as(IDS["jane@example.com"])
    assert jane.get("/members/%d/sports/volleyball" % IDS["jane@example.com"]).status_code == 403
    assert jane.post("/members/%d/sports/volleyball" % IDS["jane@example.com"], data={"csrf": _csrf(jane), "role": "Referee"}).status_code == 403
