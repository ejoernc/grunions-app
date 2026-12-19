"""Eli, Dec 15, 2026: every coach checks people in on any practice, marked coach on it or not. Someone who coaches a
practice or a sport checks in without Coach access; the coaching list alone and a plain member can't."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "coachck-admin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin

TODAY = A.today_pt().isoformat()


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        people = (("Cora", "coach"), ("Lia", "athlete"), ("Pia", "athlete"), ("Sol", "athlete"), ("Max", "athlete"), ("Ana", "athlete"))
        for first, role in people:
            d.execute("INSERT INTO members(first, last, email, role, joined) VALUES(?, 'Ck', ?, ?, 1)", (first, "%s.cc@example.com" % first.lower(), role))
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?, '18:00', '19:30', 'North Gym', 'Running')", (TODAY,))
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?, '06:00', '07:00', 'Track', 'Running')", (TODAY,))
        d.commit()
        ids = {r["first"]: r["id"] for r in d.execute("SELECT id, first FROM members")}
        pids = [r["id"] for r in d.execute("SELECT id FROM practices ORDER BY id")]
        # Lia is on the coaching list only, Pia coaches the other practice, Sol coaches a sport; Max's coach row is left
        # over from before he came off the coaching list, so the schedule doesn't show him; Ana is a member
        d.execute("INSERT INTO coaching_list(member_id, source, at) VALUES(?, 'manual', '')", (ids["Lia"],))
        d.execute("INSERT INTO practice_coaches(practice_id, member_id) VALUES(?, ?)", (pids[1], ids["Pia"]))
        d.execute("INSERT INTO practice_coaches(practice_id, member_id) VALUES(?, ?)", (pids[1], ids["Max"]))  # dropped from the list
        for first in ("Pia", "Sol"):
            d.execute("INSERT INTO coaching_list(member_id, source, at) VALUES(?, 'sport', '')", (ids[first],))
        prog = d.execute("SELECT id FROM programs LIMIT 1").fetchone()
        if prog:
            d.execute("INSERT INTO program_coaches(program_id, member_id) VALUES(?, ?)", (prog[0], ids["Sol"]))
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?, ?, 1)", (pids[0], ids["Ana"]))
        d.commit()
        return ids, pids, bool(prog)


IDS, PIDS, HAS_PROGRAM = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _check_in(c, who):
    page = c.get("/admin?date=%s&ev=p-%d" % (TODAY, PIDS[0]))
    assert page.status_code == 200
    token = re.search(r'name=csrf value="([^"]+)"', page.get_data(as_text=True)).group(1)
    r = c.post("/admin?date=%s&ev=p-%d" % (TODAY, PIDS[0]), data={"csrf": token, "member_id": who, "date": TODAY, "ev": "p-%d" % PIDS[0]})
    assert r.status_code == 302, r.status_code
    with A.app.app_context():
        return A.db().execute("SELECT 1 FROM checkins WHERE member_id=? AND practice_date=?", (who, TODAY)).fetchone() is not None


def _undo(who):
    with A.app.app_context():
        d = A.db(); d.execute("DELETE FROM checkins WHERE member_id=?", (who,)); d.commit()


def test_every_kind_of_coach_checks_people_in_on_any_practice():
    coaches = ["Cora", "Pia"] + (["Sol"] if HAS_PROGRAM else [])
    for first in coaches:
        c = _as(IDS[first])
        # Manage practice › Check in (A1 365:16433: the two sections and the slide-up), on a practice they aren't
        # marked coach on; Overview carries the Manage practice row
        assert "?view=manage" in c.get("/practices/%d" % PIDS[0]).get_data(as_text=True), first
        html = c.get("/practices/%d?view=checkin" % PIDS[0]).get_data(as_text=True)
        assert "Not checked in · 1" in html and 'id="ckSheet"' in html and "data-ckflag" in html, first
        assert _check_in(c, IDS["Ana"]), first
        _undo(IDS["Ana"])


def test_a_member_or_the_coaching_list_alone_still_cant_check_people_in():
    for first in ("Max", "Lia"):
        c = _as(IDS[first])
        assert c.get("/admin?date=%s" % TODAY).status_code == 403, first
        html = c.get("/practices/%d?view=checkin" % PIDS[0]).get_data(as_text=True)  # no Manage practice: Overview
        assert "from=practice" not in html and 'id="ckSheet"' not in html and "data-ckflag" not in html, first
        assert "?view=manage" not in html and "Manage practice" not in html, first
        html = c.get("/practices/%d?tab=people" % PIDS[0]).get_data(as_text=True)
        assert "1 going" in html and "Not checked in" not in html, first  # names and roles only (365:15507)


def test_a_practice_coach_gets_no_other_coach_access():
    # Check-in only: Lineup, creating events and editing a practice they don't coach stay as they were
    with A.app.test_request_context():
        d = A.db()
        pia = d.execute("SELECT * FROM members WHERE id=?", (IDS["Pia"],)).fetchone()
        assert A.can_check_in(pia) and not A.can_host_practice(pia) and not A.is_staff(pia)
        assert not A.can_edit_practice(PIDS[0], pia)


def _practice(date):
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?, '18:00', '19:30', 'North Gym', 'Running')", (date,))
        pid = d.execute("SELECT max(id) FROM practices").fetchone()[0]
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?, ?, 1)", (pid, IDS["Ana"]))
        d.commit()
        return pid


def test_tapping_a_name_opens_check_in_until_the_practice_ends_then_the_standard_drawer():
    import datetime as dt
    soon = _practice((A.today_pt() + dt.timedelta(days=1)).isoformat())
    past = _practice((A.today_pt() - dt.timedelta(days=1)).isoformat())
    for first in ("Cora", "Pia"):
        c = _as(IDS[first])
        html = c.get("/practices/%d?view=checkin" % soon).get_data(as_text=True)
        # Until it ends, the name opens the check-in slide-up, whose See full profile pushes the person sheet (Dec 18)
        flag = re.search(r"data-ckflag='([^']+)'", html)
        profile = "/chat/person/%d?ck=%s&amp;ev=p-%d" % (IDS["Ana"], (A.today_pt() + dt.timedelta(days=1)).isoformat(), soon)
        assert flag and profile in flag.group(1), first
        sheet = c.get(profile.replace("&amp;", "&") + "&sheet=1").get_data(as_text=True)
        assert "Not checked in" in sheet and "data-pstab=manage" in sheet, first
        html = c.get("/practices/%d?view=checkin" % past).get_data(as_text=True)
        link = re.search(r'href="(/chat/person/%d[^"]*)" data-push' % IDS["Ana"], html)
        assert link and "ck=" not in link.group(1), first
        sheet = c.get(link.group(1) + "?sheet=1").get_data(as_text=True)
        assert "Not checked in" not in sheet and "Ana Ck" in sheet, first
    # Members and the coaching list alone still see a plain list
    for first in ("Max", "Lia"):
        html = _as(IDS[first]).get("/practices/%d?view=checkin" % soon).get_data(as_text=True)
        assert not re.search(r'href="/chat/person/%d[^"]*" data-push' % IDS["Ana"], html), first


def test_practice_chat_tab_names_its_day_and_says_when_its_empty():
    """Event page · Chat (A1 365:16081): Messages › Day ("FRI DEC 18 · RUNNING PRACTICE") over the thread, and a note
    until the first message, so an empty chat doesn't read as broken (Eli, Dec 18)."""
    pid = PIDS[0]
    with A.app.app_context():
        p = A.db().execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        day = A.dt.date.fromisoformat(str(p["date"])[:10])
        label = "%s %s %d · %s" % (day.strftime("%a"), day.strftime("%b"), day.day, A.practice_title(p))
    page = _as(IDS["Ana"]).get("/practices/%d?tab=chat" % pid).get_data(as_text=True)
    assert "<p class=pqday>%s</p>" % label in page
    assert "<div class=pqempty><p class=rg-note>No messages yet.</p></div>" in page and "id=chatSeed" in page and "Message the team" in page


def test_people_tab_gives_whoever_checks_in_the_check_in_groups_and_members_names_and_roles():
    """Eli, Dec 18: People keeps N coaching, then, for whoever can check in, Check-in's Checked in and Not checked in
    groups with the Check in button and Add someone who's here; a check-in from there comes back to People."""
    pid = PIDS[0]
    coach = _as(IDS["Pia"]).get("/practices/%d?tab=people" % pid).get_data(as_text=True)  # coaches the other practice
    assert "coaching</h2>" in coach or "coaching<" in coach
    assert "Checked in · " in coach and "Not checked in · " in coach and "Add someone who" in coach
    assert "<input type=hidden name=tab value=people>" in coach
    assert 'name=back value="/practices/%d?tab=people#pqTabs"' % pid in coach
    member = _as(IDS["Ana"]).get("/practices/%d?tab=people" % pid).get_data(as_text=True)
    assert "Not checked in · " not in member and "Add someone who" not in member and " going<" in member
