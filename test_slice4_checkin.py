"""Slice 4: the check-in sheet (Regulars · Main 331:2158 check in anyway, 331:2253 walk-in) and M8, a check-in that
belongs to one event. Flags come from the person's records for the association that insures the event's sport."""
import json
import os
import re
import sqlite3
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "ckadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import checkinref
import clubadmin

TODAY = A.today_pt().isoformat()


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        if not fam:
            d.execute("INSERT INTO sport_families(slug, name) VALUES('team','Team sports')")
            fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        d.execute("UPDATE programs SET active=0")
        for slug, name, body in (("masters", "Masters", "usms"), ("running", "Running", "self")):
            d.execute("INSERT OR IGNORE INTO programs(family_id, slug, name, public_name, governing_body, active) VALUES(?,?,?,?,?,1)",
                      (fam[0], slug, name, name, body))
        d.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES('Ad','Min','ckadmin@example.com','athlete',1,1)")
        for first in ("Theo", "Nina", "Ella", "Sam"):
            d.execute("INSERT INTO members(first, last, email, role, joined) VALUES(?, 'Test', ?, 'athlete', 1)", (first, "%s.ck@example.com" % first.lower()))
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?, '18:00', '19:30', 'North Gym', 'Masters')", (TODAY,))
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES('2030-01-08', '18:00', '19:30', 'Track', 'Running')")
        d.commit()
        ids = {r["first"]: r["id"] for r in d.execute("SELECT id, first FROM members")}
        pids = {r["sport"]: r["id"] for r in d.execute("SELECT id, sport FROM practices")}
        # Nina sent her number; Ella's was checked but ran out; Sam is on the free trial
        d.execute("""INSERT INTO external_memberships(member_id, body, number, status, valid_until) VALUES(?, 'usms', '55-1', 'pending', '')""", (ids["Nina"],))
        d.execute("""INSERT INTO external_memberships(member_id, body, number, status, valid_until) VALUES(?, 'usms', '55-2', 'verified', '2020-01-31')""", (ids["Ella"],))
        d.execute("UPDATE members SET trial_acknowledged_at=? WHERE id=?", (TODAY, ids["Sam"]))
        d.commit()
        return ids, pids


IDS, PIDS = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _flags(first, sport="Masters"):
    with A.app.test_request_context():
        A.session["mid"] = IDS["Ad"]
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (IDS[first],)).fetchone()
        p = d.execute("SELECT * FROM practices WHERE id=?", (PIDS[sport],)).fetchone()
        return A.checkin_flags(d, m, p, A.checkin_status_items(d, m, p, TODAY))


def test_missing_number_names_the_association_from_the_records():
    flags = _flags("Theo")
    assert flags[0]["title"] == "US Masters Swimming"
    assert flags[0]["line"] == "No member # on file, so insurance isn't confirmed"
    assert flags[0]["fix"] == "Fix" and flags[0]["href"]


def test_a_number_waiting_for_a_check_or_the_free_trial_is_not_missing():
    assert not [f for f in _flags("Nina") if f["title"] == "US Masters Swimming"]
    assert not [f for f in _flags("Sam") if f["title"] == "US Masters Swimming"]


def test_an_expired_record_says_when():
    line = next(f["line"] for f in _flags("Ella") if f["title"] == "US Masters Swimming")
    assert line.startswith("Expired ") and line.endswith(", so insurance isn't confirmed")


def test_a_self_insured_sport_asks_no_insurance():
    assert not [f for f in _flags("Theo", "Running") if "member #" in f["line"]]


def test_the_sheet_matches_the_frames_and_has_no_pool_words():
    html = _as(IDS["Ad"]).get("/admin?date=%s" % TODAY).get_data(as_text=True)
    sheet = html[html.index('id="ckSheet"'):html.index("</dialog>", html.index('id="ckSheet"'))]
    assert "Check-in · " in sheet  # eyebrow names the event
    # Eli, Dec 18: no membership without payment, so the slide-up asks Paid drop-in, Visitor or Paid member
    for words in ("Paid drop-in", "Paid for today&#39;s ", "Visitor", "Here as a guest today.", "Paid member", "See full profile"):
        assert words in sheet, words
    assert "free trial" not in sheet
    assert "Not on file yet" in sheet and "Checking in anyway is noted for the board." in sheet
    assert "Not today" in sheet and "rg-stpill not-cleared" in sheet and ">Missing<" in sheet
    assert "pool" not in html.lower() and "water polo" not in sheet.lower()
    js = A.CHECKIN_JS
    assert "Check in anyway" in js and "on file for " in js and "isn\u2019t a member yet. How is " in js


def test_theos_row_names_the_association_and_fix_opens_the_sheet():
    html = _as(IDS["Ad"]).get("/admin?date=%s&filt=going&q=Theo" % TODAY).get_data(as_text=True)
    assert "Not cleared · US Masters Swimming missing" in html
    raw = re.search(r"data-ckflag='([^']+)'", html).group(1).replace("&#34;", '"').replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")
    info = json.loads(raw)
    assert info["first"] == "Theo" and info["flags"][0]["title"] == "US Masters Swimming"


def test_check_in_sets_going_and_here_and_links_the_event():
    c = _as(IDS["Ad"])
    html = c.get("/admin?date=%s" % TODAY).get_data(as_text=True)
    csrf = re.search(r'name=csrf value="([^"]+)"', html).group(1)
    ev = "p-%d" % PIDS["Masters"]
    c.post("/admin?date=%s" % TODAY, data={"csrf": csrf, "member_id": IDS["Nina"], "date": TODAY, "ev": ev, "visit": "guest"})
    with A.app.app_context():
        d = A.db()
        ck = d.execute("SELECT * FROM checkins WHERE member_id=? AND practice_date=?", (IDS["Nina"], TODAY)).fetchone()
        assert ck and ck["event_ref"] == "practice:%d" % PIDS["Masters"]
        assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (PIDS["Masters"], IDS["Nina"])).fetchone()[0] == 1
        assert not (ck["anyway"] or "")  # nothing was missing for Nina (her number waits for a check)


def test_checking_in_anyway_is_noted_and_shows_on_the_person_sheet():
    c = _as(IDS["Ad"])
    csrf = re.search(r'name=csrf value="([^"]+)"', c.get("/admin?date=%s" % TODAY).get_data(as_text=True)).group(1)
    c.post("/admin?date=%s" % TODAY, data={"csrf": csrf, "member_id": IDS["Theo"], "date": TODAY, "ev": "p-%d" % PIDS["Masters"]})
    with A.app.app_context():
        ck = A.db().execute("SELECT * FROM checkins WHERE member_id=? AND practice_date=?", (IDS["Theo"], TODAY)).fetchone()
    assert ck["anyway"].startswith("US Masters Swimming") and ck["event_ref"] == "practice:%d" % PIDS["Masters"]
    sheet = c.get("/chat/person/%d?sheet=1&ck=%s&ev=p-%d" % (IDS["Theo"], TODAY, PIDS["Masters"])).get_data(as_text=True)
    assert "Checked in anyway" in sheet and "without US Masters Swimming" in sheet


# ---------- M8: existing check-ins matched by date and place ----------

def _old_file():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE practices(id INTEGER PRIMARY KEY, date TEXT, location TEXT, cancelled INTEGER DEFAULT 0)")
    conn.execute("CREATE TABLE checkins(id INTEGER PRIMARY KEY, member_id INTEGER, practice_date TEXT, location TEXT)")
    conn.executemany("INSERT INTO practices(id, date, location, cancelled) VALUES(?,?,?,?)", [
        (1, "2026-11-03", "Marina High School", 0),                                   # the only event that day
        (2, "2026-11-04", "North Gym", 0), (3, "2026-11-04", "South Field", 0),        # two places
        (4, "2026-11-05", "Track", 0), (5, "2026-11-05", "Track", 0),                  # two at one place
        (6, "2026-11-06", "Track", 1)])                                               # cancelled only
    conn.executemany("INSERT INTO checkins(id, member_id, practice_date, location) VALUES(?,?,?,?)", [
        (1, 1, "2026-11-03", "Marina HS · Tue"), (2, 1, "2026-11-04", "South Field"), (3, 1, "2026-11-05", "Track"),
        (4, 1, "2026-11-06", "Track"), (5, 1, "2026-11-07", "Other")])
    return conn


def test_backfill_links_one_event_by_date_and_place_and_leaves_two_unlinked():
    conn = _old_file()
    before = conn.execute("SELECT id, member_id, practice_date, location FROM checkins ORDER BY id").fetchall()
    checkinref._event_ref(conn)
    refs = dict(conn.execute("SELECT id, event_ref FROM checkins"))
    assert not [r for r in conn.execute("SELECT anyway FROM checkins") if r[0]]  # older check-ins stay blank
    assert refs == {1: "practice:1", 2: "practice:3", 3: None, 4: None, 5: None}
    assert conn.execute("SELECT id, member_id, practice_date, location FROM checkins ORDER BY id").fetchall() == before


def test_event_keys_map_to_refs():
    assert checkinref.ref_for_key("p-12") == "practice:12" and checkinref.ref_for_key("l-4") == "lineup:4"
    assert checkinref.ref_for_key("x-1") == "" and checkinref.ref_for_key("") == ""


def test_a_rule_tied_to_another_sport_isnt_asked_on_this_one():
    """Eli, Dec 18: a water polo practice showed Open-water insurance missing. A rule linked only to another sport
    stays off this sport's check-in; a rule tied to this sport stays on."""
    with A.app.app_context():
        d = A.db()
        masters = d.execute("SELECT id FROM programs WHERE slug='masters'").fetchone()[0]
        running = d.execute("SELECT id FROM programs WHERE slug='running'").fetchone()[0]
        for name, prog in (("Open-water insurance test", running), ("Masters waiver test", masters)):
            rid = d.execute("INSERT INTO requirements(name, applies_to, keywords, expires, active) VALUES(?, 'athlete', '', 1, 1)", (name,)).lastrowid
            d.execute("INSERT INTO requirement_programs(requirement_id, program_id) VALUES(?, ?)", (rid, prog))
        d.commit()
    with A.app.test_request_context():
        A.session["mid"] = IDS["Ad"]
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (IDS["Theo"],)).fetchone()
        names = {it["name"] for it in A.checkin_status_items(d, m, d.execute("SELECT * FROM practices WHERE id=?", (PIDS["Masters"],)).fetchone(), TODAY)}
        assert "Masters waiver test" in names and "Open-water insurance test" not in names, names
        names = {it["name"] for it in A.checkin_status_items(d, m, d.execute("SELECT * FROM practices WHERE id=?", (PIDS["Running"],)).fetchone(), TODAY)}
        assert "Open-water insurance test" in names and "Masters waiver test" not in names, names


def test_a_rule_on_no_sport_or_on_a_sport_thats_off_isnt_asked_at_check_in():
    """Eli, Dec 18: Open-water insurance, sitting on no sport, showed as missing on a water polo practice, and Open
    water is off. An event asks only for what its sport's Rules list while that sport is on."""
    with A.app.app_context():
        d = A.db()
        masters = d.execute("SELECT id FROM programs WHERE slug='masters'").fetchone()[0]
        off = d.execute("SELECT id FROM programs WHERE slug='open-water'").fetchone()[0]  # seeded, switched off
        loose = d.execute("INSERT INTO requirements(name, applies_to, keywords, expires, active) VALUES('Loose rule test', 'athlete', '', 1, 1)").lastrowid
        both = d.execute("INSERT INTO requirements(name, applies_to, keywords, expires, active) VALUES('Masters and open water test', 'athlete', '', 1, 1)").lastrowid
        for prog in (masters, off):
            d.execute("INSERT INTO program_rules(program_id, requirement_id, roles, everyone, enforced, timing, within_days, verification, tracks_expiration) VALUES(?,?,'athlete',0,1,'before_first',0,'review',1)", (prog, both))
            d.execute("INSERT INTO requirement_programs(requirement_id, program_id) VALUES(?, ?)", (both, prog))
        d.commit()
    with A.app.test_request_context():
        A.session["mid"] = IDS["Ad"]
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (IDS["Theo"],)).fetchone()
        names = {it["name"] for it in A.checkin_status_items(d, m, d.execute("SELECT * FROM practices WHERE id=?", (PIDS["Masters"],)).fetchone(), TODAY)}
        assert "Loose rule test" not in names and "Masters and open water test" in names, names
        d.execute("UPDATE programs SET active=0 WHERE id=?", (masters,))
        A.g.pop("_people_reqs", None)
        names = {it["name"] for it in A.checkin_status_items(d, m, d.execute("SELECT * FROM practices WHERE id=?", (PIDS["Masters"],)).fetchone(), TODAY)}
        d.execute("UPDATE programs SET active=1 WHERE id=?", (masters,))
        d.commit()
        assert "Masters and open water test" not in names, names


def test_open_water_insurance_is_moved_onto_open_water_only_once():
    """The live rule sat on no sport (and could sit on another): it goes to Open Water Swimming alone, which lists it."""
    with A.app.app_context():
        d = A.db()
        ow = d.execute("SELECT id FROM programs WHERE slug='open-water'").fetchone()[0]
        masters = d.execute("SELECT id FROM programs WHERE slug='masters'").fetchone()[0]
        rid = d.execute("SELECT id FROM requirements WHERE lower(name)='open-water insurance'").fetchone()[0]
        d.execute("DELETE FROM requirement_programs WHERE requirement_id=?", (rid,))
        d.execute("DELETE FROM program_rules WHERE requirement_id=?", (rid,))
        d.execute("INSERT INTO requirement_programs(requirement_id, program_id) VALUES(?, ?)", (rid, masters))
        d.execute("DELETE FROM club_meta WHERE key='openwater_rule_only_v1'")
        clubadmin.ensure(d); d.commit()
        assert [r[0] for r in d.execute("SELECT program_id FROM requirement_programs WHERE requirement_id=?", (rid,))] == [ow]
        assert [r[0] for r in d.execute("SELECT program_id FROM program_rules WHERE requirement_id=?", (rid,))] == [ow]
        d.execute("INSERT INTO requirement_programs(requirement_id, program_id) VALUES(?, ?)", (rid, masters))  # an admin's later choice stays
        clubadmin.ensure(d); d.commit()
        assert masters in [r[0] for r in d.execute("SELECT program_id FROM requirement_programs WHERE requirement_id=?", (rid,))]
        d.execute("DELETE FROM requirement_programs WHERE requirement_id=? AND program_id=?", (rid, masters)); d.commit()
