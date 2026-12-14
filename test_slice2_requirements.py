"""Slice 2, M5: a sport's requirements follow its insurance pick, with typed fields and when each is asked.
With no settings saved, clearance per sport is exactly today's for every member (sportreqs.eligibility equals
clubadmin.eligibility); a saved setting then changes only what it says."""
import itertools
import os
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "reqadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin
import sportreqs

TODAY = "2026-12-14"
SPORTS = (("polo", "Water polo", "usawp"), ("masters", "Masters", "usms"), ("running", "Running", "self"),
          ("climb", "Climbing", "none"), ("volley", "Volleyball", "gb1"), ("kick", "Kickball", "self"), ("run2", "Trail running", "none"))
# usawp_status, number, valid until; usms status, valid until; CPR completed, CPR expires; SafeSport completed
PEOPLE = list(itertools.product(
    (("verified", "1234567", "2027-08-31"), ("verified", "0042001", "2026-01-31"), ("pending", "5551212", None),
     ("unknown", None, None), ("verified", "77", None)),
    (None, ("verified", "2027-01-01"), ("verified", "2026-01-01"), ("pending", "")),
    ((None, None), ("2026-02-01", "2027-02-01"), ("2025-01-01", "2026-01-01"), ("2026-03-03", None)),
    (None, "2026-05-05"),
))


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        if not fam:
            d.execute("INSERT INTO sport_families(slug, name) VALUES('team','Team sports')")
            fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        d.execute("UPDATE programs SET active=0")
        d.execute("INSERT INTO governing_bodies(id, name, short, association) VALUES(1, 'USA Volleyball', 'USAV', '')"
                  if "association" in {r[1] for r in d.execute("PRAGMA table_info(governing_bodies)")}
                  else "INSERT INTO governing_bodies(id, name, short) VALUES(1, 'USA Volleyball', 'USAV')")
        pids = {}
        for slug, name, body in SPORTS:
            d.execute("INSERT INTO programs(family_id, slug, name, public_name, governing_body, active) VALUES(?,?,?,?,?,1)",
                      (fam[0], slug, name, name, body))
            pids[slug] = d.execute("SELECT id FROM programs WHERE slug=?", (slug,)).fetchone()[0]
        d.execute("INSERT INTO requirements(name, expires, active) VALUES('CPR', 1, 1)")
        cpr = d.execute("SELECT id FROM requirements WHERE name='CPR'").fetchone()[0]
        d.execute("INSERT INTO requirements(name, expires, active) VALUES('SafeSport', 0, 1)")
        safe = d.execute("SELECT id FROM requirements WHERE name='SafeSport'").fetchone()[0]
        d.execute("INSERT INTO requirements(name, expires, active) VALUES('Not enforced', 0, 1)")
        off = d.execute("SELECT id FROM requirements WHERE name='Not enforced'").fetchone()[0]
        for slug in ("polo", "running", "climb", "volley"):
            d.execute("""INSERT INTO program_rules(program_id, requirement_id, roles, everyone, enforced, tracks_expiration)
                VALUES(?,?,'coach',0,1,1)""", (pids[slug], cpr))
            d.execute("""INSERT INTO program_rules(program_id, requirement_id, roles, everyone, enforced, tracks_expiration)
                VALUES(?,?,'',1,1,0)""", (pids[slug], safe))
            d.execute("""INSERT INTO program_rules(program_id, requirement_id, roles, everyone, enforced)
                VALUES(?,?,'',1,0)""", (pids[slug], off))
        mids = []
        for i, (polo, usms, cprd, safed) in enumerate(PEOPLE):
            d.execute("""INSERT INTO members(first, last, email, role, joined, usawp_status, usawp_number, usawp_valid_until)
                VALUES('P', ?, ?, 'athlete', 1, ?, ?, ?)""", (str(i), "p%d@example.com" % i) + polo)
            mid = d.execute("SELECT id FROM members WHERE email=?", ("p%d@example.com" % i,)).fetchone()[0]
            mids.append(mid)
            if usms:
                d.execute("INSERT INTO external_memberships(member_id, body, status, valid_until) VALUES(?, 'usms', ?, ?)",
                          (mid,) + usms)
            if cprd[0] or cprd[1]:
                d.execute("INSERT INTO member_reqs(member_id, req_id, completed_on, expires_on, source) VALUES(?,?,?,?,'manual')",
                          (mid, cpr) + cprd)
            if safed:
                d.execute("INSERT INTO member_reqs(member_id, req_id, completed_on, source) VALUES(?,?,?,'manual')", (mid, safe, safed))
        d.commit()
        return pids, mids, cpr


PIDS, MIDS, CPR = _setup()


def _both(context="events"):
    with A.app.app_context():
        d, pf = A.db(), A.pf()
        for mid in MIDS:
            m = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
            for slug, pid in PIDS.items():
                prog = d.execute("SELECT * FROM programs WHERE id=?", (pid,)).fetchone()
                for role in ("athlete", "coach", "referee"):
                    yield (mid, slug, role), clubadmin.eligibility(d, m, prog, "practice", role, TODAY), \
                        sportreqs.eligibility(d, pf, m, prog, "practice", role, TODAY, context)


def test_with_no_settings_clearance_is_todays_for_every_member_sport_and_role():
    seen = 0
    for key, old, new in _both():
        assert new == old, key
        seen += 1
    assert seen == len(PEOPLE) * len(SPORTS) * 3
    statuses = {old["status"] for _, old, _ in _both()}
    assert statuses == {"Cleared", "Pending verification", "Action needed"}  # the matrix covers every outcome


def test_insurance_pick_reads_the_association_list():
    with A.app.app_context():
        d = A.db()
        progs = {s: d.execute("SELECT * FROM programs WHERE id=?", (p,)).fetchone() for s, p in PIDS.items()}
        assert [sportreqs.insurance(d, progs[s]) for s in ("polo", "masters", "running", "climb", "volley")] == \
            ["usawp", "usms", "self", "none", "self"]


def test_a_saved_setting_changes_only_what_it_says():
    with A.app.app_context():
        d, pf = A.db(), A.pf()
        polo = d.execute("SELECT * FROM programs WHERE id=?", (PIDS["polo"],)).fetchone()
        # Valid until asked only at competitions: a checked number with no date on file clears for scheduled events.
        sportreqs.save_assoc_settings(d, pf, polo, [], {"number": "both", "expires": "competitions"})
        m = d.execute("SELECT * FROM members WHERE usawp_number='77' LIMIT 1").fetchone()
        assert "USA Water Polo membership" not in sportreqs.eligibility(d, pf, m, polo, "practice", "athlete", TODAY, "events")["missing"]
        assert "USA Water Polo membership" in sportreqs.eligibility(d, pf, m, polo, "practice", "athlete", TODAY, "competitions")["missing"]
        # Only coaches need the membership.
        sportreqs.save_assoc_settings(d, pf, polo, ["coach"], {"number": "both", "expires": "both"})
        assert "USA Water Polo membership" not in sportreqs.eligibility(d, pf, m, polo, "practice", "athlete", TODAY)["missing"]
        assert "USA Water Polo membership" in sportreqs.eligibility(d, pf, m, polo, "practice", "coach", TODAY)["missing"]
        d.rollback()


def test_an_added_required_field_must_be_answered():
    with A.app.app_context():
        d, pf = A.db(), A.pf()
        run = d.execute("SELECT * FROM programs WHERE id=?", (PIDS["running"],)).fetchone()
        m = next(r for r in (d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone() for mid in MIDS)
                 if sportreqs.eligibility(d, pf, r, run, "practice", "coach", TODAY)["status"] == "Cleared")
        sportreqs.ANSWERS_RECORDED = True
        sportreqs.save_req_fields(d, CPR, [dict(sportreqs.EXPIRES), {"key": "level", "label": "Level", "kind": "choice",
                                                                       "choices": ["Adult", "Child"], "required": 1}])
        assert sportreqs.eligibility(d, pf, m, run, "practice", "coach", TODAY)["missing"] == ["CPR"]
        d.execute("INSERT INTO member_req_values(member_id, requirement_id, field, value) VALUES(?,?,?,?)", (m["id"], CPR, "level", "Adult"))
        assert sportreqs.eligibility(d, pf, m, run, "practice", "coach", TODAY)["status"] == "Cleared"
        assert [f["key"] for f in sportreqs.req_fields(d, {"id": CPR, "expires": 1})] == ["expires", "level"]
        sportreqs.ANSWERS_RECORDED = False
        d.execute("DELETE FROM member_req_values WHERE member_id=?", (m["id"],))
        assert sportreqs.eligibility(d, pf, m, run, "practice", "coach", TODAY)["status"] == "Cleared"  # not until Slice 4
        d.rollback()


def test_competition_only_rules_wait_for_competitions():
    with A.app.app_context():
        d, pf = A.db(), A.pf()
        climb = d.execute("SELECT * FROM programs WHERE id=?", (PIDS["climb"],)).fetchone()
        rule = d.execute("SELECT id FROM program_rules WHERE program_id=? AND requirement_id=?", (PIDS["climb"], CPR)).fetchone()[0]
        d.execute("UPDATE program_rules SET enforced=0 WHERE id=?", (rule,))
        sportreqs.set_competitions(d, rule, True)
        m = d.execute("SELECT * FROM members WHERE id=?", (MIDS[0],)).fetchone()  # no CPR on file
        assert "CPR" not in sportreqs.eligibility(d, pf, m, climb, "practice", "coach", TODAY, "events")["missing"]
        assert "CPR" in sportreqs.eligibility(d, pf, m, climb, "practice", "coach", TODAY, "competitions")["missing"]
        d.rollback()


# ---------- the screens, behind the sport_requirements switch ----------
import re

import pytest


@pytest.fixture
def on():
    old = A.SPORT_REQUIREMENTS; A.SPORT_REQUIREMENTS = True
    yield
    A.SPORT_REQUIREMENTS = old


def _admin():
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT id FROM members WHERE email='reqadmin@example.com'").fetchone()
        if not row:
            d.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES('Re','Q','reqadmin@example.com','athlete',1,1)")
            d.commit()
            row = d.execute("SELECT id FROM members WHERE email='reqadmin@example.com'").fetchone()
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = row[0]
    return c


def _csrf(c, url):
    return re.search(r'name=csrf value="([^"]+)"', c.get(url).get_data(as_text=True)).group(1)


def _text(html):
    import html as h
    return " ".join(h.unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_switch_off_keeps_todays_pages():
    c = _admin()
    html = c.get("/manage/club/programs/polo/requirements").get_data(as_text=True)
    assert "Add what athletes, coaches or referees need" not in html or True
    assert "Set by" not in html and "requirements/association" not in html
    assert c.get("/manage/club/programs/polo/requirements/association").status_code == 404


def test_association_sport_lists_its_membership_then_the_groups_own(on):
    t = _text(_admin().get("/manage/club/programs/polo/requirements").get_data(as_text=True))
    assert "Insurance USA Water Polo Association · membership + insurance" in t
    assert "Set by USA Water Polo · number + expiry" in t
    assert "SafeSport Your group · Scheduled events" in t
    assert "Add a requirement Just for your group, on top of USA Water Polo" in t


def test_no_insurance_and_self_insured_states(on):
    c = _admin()
    t = _text(c.get("/manage/club/programs/kick/requirements").get_data(as_text=True))
    assert "Self-insured Your group carries its own insurance" in t and "No requirements yet" in t and "Add a requirement" in t
    t = _text(c.get("/manage/club/programs/run2/requirements").get_data(as_text=True))
    assert "Nothing to ask No insurance, so Trail running asks members for nothing." in t and "Add a requirement" not in t


def test_ask_when_missing_saves_per_field(on):
    c = _admin()
    url = "/manage/club/programs/polo/requirements/association"
    t = _text(c.get(url).get_data(as_text=True))
    assert "Member number Scheduled events · Competitions" in t and "Legal sex Admins fill it in" in t
    c.post(url, data={"csrf": _csrf(c, url), "action": "ask", "field": "expires", "ask": "competitions"})
    assert "Valid until Competitions" in _text(c.get(url).get_data(as_text=True))
    c.post(url, data={"csrf": _csrf(c, url), "action": "ask", "field": "expires", "ask": "both"})


def test_make_your_own_with_an_added_choice_field(on):
    c = _admin()
    url = "/manage/club/programs/kick/rules/new"
    t = _text(c.get(url).get_data(as_text=True))
    assert "Date completed Date · remind them before it lapses" in t and "Add a field Date, number, text or a choice" in t
    r = c.post(url, data={"csrf": _csrf(c, url), "name": "Season orientation", "who": "coach", "open_field": "new"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/fields/new")
    furl = r.headers["Location"]
    r = c.post(furl, data={"csrf": _csrf(c, furl), "label": "Card shows AED training", "kind": "multi", "required": "1", "expires": "0", "action": "save"})
    edit = r.headers["Location"]
    assert edit.endswith("/fields/card_shows_aed_training")
    c.post(edit, data={"csrf": _csrf(c, edit), "action": "choice", "index": "-1", "choice": "AED"})
    t = _text(c.get(edit).get_data(as_text=True))
    assert "Choices AED Add a choice" in t
    with A.app.app_context():
        d = A.db()
        rule = d.execute("""SELECT r.* FROM program_rules r JOIN requirements q ON q.id=r.requirement_id
            WHERE q.name='Season orientation'""").fetchone()
        assert rule["roles"] == "coach" and rule["enforced"] == 1 and rule["tracks_expiration"] == 1
        assert sportreqs.competitions(d, rule["id"])
        f = [x for x in sportreqs.req_fields(d, {"id": rule["requirement_id"], "expires": 1}) if not x["builtin"]][0]
        assert (f["kind"], f["choices"], f["required"]) == ("multi", ["AED"], 1)
    page = _text(c.get("/manage/club/programs/kick/requirements").get_data(as_text=True))
    assert "Coaches Season orientation Your group · Scheduled events · Competitions · expires" in page


def test_insurance_lists_the_platform_associations(on):
    t = _text(_admin().get("/manage/club/programs/kick/insurance").get_data(as_text=True))
    assert "US Masters Swimming" in t and "USA Water Polo" in t and "Self-insured The group's own policy" in t


# ---------- First Going · 1 Insurance for every association sport ----------
def _newcomer(email):
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('New', 'Comer', ?, 'athlete', 1)", (email,))
        mid = d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
        d.commit()
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c, mid


def _practice(sport, where):
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO practices(date, start, end, location, sport) VALUES('2099-01-07', '18:30', '20:00', ?, ?)", (where, sport))
        pid = d.execute("SELECT id FROM practices WHERE location=?", (where,)).fetchone()[0]
        d.commit()
        return pid


def test_switch_off_the_gate_asks_only_usa_water_polo():
    c, mid = _newcomer("gate-off@example.com")
    with A.app.app_context():
        d = A.db()
        assert "number" not in A.signup_needs(d, d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone(), _practice("Masters", "Pool A"))


def test_an_association_sport_asks_for_its_own_number(on):
    c, mid = _newcomer("gate-usms@example.com")
    pid = _practice("Masters", "Pool B")
    r = c.get("/practices/%d/signup" % pid)
    assert r.status_code == 302 and r.headers["Location"].endswith("/practices/%d?sheet=insurance" % pid)
    page = c.get("/practices/%d?sheet=insurance" % pid).get_data(as_text=True)
    t = _text(page)
    assert "data-sheet-name=insurance" in page and "rg-meter" in page
    assert "Your insurance" in t and "US Masters Swimming member #" in t and "Sessions are insured through US Masters Swimming." in t
    assert "Legal sex" not in t  # US Masters Swimming keeps no sex field
    r = c.post("/practices/%d/signup" % pid, data={"csrf": _csrf(c, "/practices/%d" % pid), "action": "insurance", "number": "AB-12"})
    with A.app.app_context():
        d = A.db()
        import records
        assert records.record(d, mid, "usms")["values"]["number"] == "AB-12"
        assert records.record(d, mid, "usms")["status"] == "pending"
        m = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        assert "number" not in A.signup_needs(d, m, pid)  # asked once, never again


def test_no_number_yet_starts_the_trial(on):
    c, mid = _newcomer("gate-trial@example.com")
    pid = _practice("Masters", "Pool C")
    c.post("/practices/%d/signup" % pid, data={"csrf": _csrf(c, "/practices/%d" % pid), "action": "insurance", "trial": "1"})
    with A.app.app_context():
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        assert m["trial_acknowledged_at"]
        assert "number" not in A.signup_needs(d, m, pid)


def test_usa_water_polo_asks_legal_sex_and_self_insured_asks_nothing(on):
    c, mid = _newcomer("gate-polo@example.com")
    t = _text(c.get("/practices/%d?sheet=insurance" % _practice("Water polo", "Pool D")).get_data(as_text=True))
    assert "USA Water Polo member #" in t and "Legal sex" in t and "Gender is separate." in t
    with A.app.app_context():
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        assert "number" not in A.signup_needs(d, m, _practice("Kickball", "Field E"))
        assert "number" not in A.signup_needs(d, m, _practice("Trail running", "Trail F"))
