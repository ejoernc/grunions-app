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
    assert " going</h2>" in coach and "Not checked in · " not in coach and "Add someone who" in coach  # nobody here yet: Going only
    assert "<input type=hidden name=tab value=people>" in coach
    assert 'name=back value="/practices/%d?tab=people#pqTabs"' % pid in coach
    member = _as(IDS["Ana"]).get("/practices/%d?tab=people" % pid).get_data(as_text=True)
    assert "Not checked in · " not in member and "Add someone who" not in member and " going<" in member



def _token(c, url):
    """The session's CSRF token (the page may have no form once its practice has ended)."""
    c.get(url)
    with c.session_transaction() as s:
        s.setdefault("csrf", "test-csrf")
        return s["csrf"]


def test_coaches_count_as_going_until_they_pass():
    """Eli, Dec 18: "Coaches should be counted as going to the practice." A coach on the practice with no answer is
    Going (on People, Who's going and check-in); a coach who tapped Pass isn't."""
    pid = PIDS[1]  # Pia coaches it (Max's row is left over, he's off the coaching list); nobody has answered
    def going():
        page = _as(IDS["Ana"]).get("/practices/%d?tab=people" % pid).get_data(as_text=True)
        return page.split("going</h2>", 1)[1].split("</section>", 1)[0]
    with A.app.app_context():
        d = A.db(); d.execute("DELETE FROM rsvps WHERE practice_id=?", (pid,)); d.commit()
    assert "Pia Ck" in going()
    with A.app.app_context():
        d = A.db(); d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?, ?, 0)", (pid, IDS["Pia"])); d.commit()
    assert "Pia Ck" not in going()
    with A.app.app_context():
        d = A.db(); d.execute("DELETE FROM rsvps WHERE practice_id=?", (pid,)); d.commit()


def test_people_shows_going_only_until_someone_is_checked_in():
    pid = PIDS[0]
    url = "/practices/%d?tab=people" % pid
    before = _as(IDS["Pia"]).get(url).get_data(as_text=True)
    assert " going</h2>" in before and "Checked in · " not in before
    assert _check_in(_as(IDS["Pia"]), IDS["Ana"])
    after = _as(IDS["Pia"]).get(url).get_data(as_text=True)
    _undo(IDS["Ana"])
    assert "Checked in · 1" in after and "Not checked in · " in after


def test_any_coach_adds_makes_head_or_removes_a_coach_on_this_practice_only():
    """Eli, Dec 18: any coach adds coaches, makes one head coach or removes one, per practice (never the series)."""
    pid = PIDS[0]
    pia = _as(IDS["Pia"])  # coaches the other practice, no Coach access
    url = "/practices/%d?tab=people" % pid
    page = pia.get(url).get_data(as_text=True)
    assert "data-open-dialog=pqCoaches" in page and "series_all" not in page
    tok = _token(pia, url)
    r = pia.post("/practices/%d" % pid, data={"csrf": tok, "pid": pid, "action": "coaches", "coach": [IDS["Pia"], IDS["Lia"]], "lead": IDS["Lia"], "back": "people"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/practices/%d?tab=people#pqTabs" % pid)
    with A.app.app_context():
        rows = {m: lead for m, lead in A.db().execute("SELECT member_id, is_lead FROM practice_coaches WHERE practice_id=?", (pid,))}
    assert rows == {IDS["Pia"]: 0, IDS["Lia"]: 1}, rows
    page = pia.get(url).get_data(as_text=True)
    assert 'id="pqCoach%d"' % IDS["Lia"] in page and "Make Lia head coach" not in page and "Message Lia" in page
    assert "Make Pia head coach" in page and "Remove Pia from this practice" in page
    pia.post("/practices/%d" % pid, data={"csrf": tok, "pid": pid, "action": "coach_lead", "member_id": IDS["Pia"], "back": "people"})
    pia.post("/practices/%d" % pid, data={"csrf": tok, "pid": pid, "action": "coach_remove", "member_id": IDS["Lia"], "back": "people"})
    with A.app.app_context():
        d = A.db()
        rows = {m: lead for m, lead in d.execute("SELECT member_id, is_lead FROM practice_coaches WHERE practice_id=?", (pid,))}
        other = {m for (m,) in d.execute("SELECT member_id FROM practice_coaches WHERE practice_id=?", (PIDS[1],))}
        d.execute("DELETE FROM practice_coaches WHERE practice_id=?", (pid,)); d.commit()
    assert rows == {IDS["Pia"]: 1}, rows
    assert other == {IDS["Pia"], IDS["Max"]}, other  # the other practice is untouched
    ana = _as(IDS["Ana"])
    r = ana.post("/practices/%d" % pid, data={"csrf": _token(ana, url), "pid": pid, "action": "coach_remove", "member_id": IDS["Pia"]})
    assert r.status_code == 403


def test_members_see_names_only_on_people():
    """Eli, Dec 18: "only admin and coaches see that.. regular members just see someone's name", and "Regular athletes
    can see if a coach is a head coach"."""
    with A.app.app_context():
        d = A.db(); d.execute("INSERT INTO practice_coaches(practice_id, member_id, is_lead) VALUES(?, ?, 1)", (PIDS[0], IDS["Pia"])); d.commit()
    page = _as(IDS["Ana"]).get("/practices/%d?tab=people" % PIDS[0]).get_data(as_text=True)
    with A.app.app_context():
        d = A.db(); d.execute("DELETE FROM practice_coaches WHERE practice_id=?", (PIDS[0],)); d.commit()
    pane = page.split("id=pqTabs", 1)[1].split("</main>", 1)[0]
    assert "Pia Ck" in pane and "<small>Head coach</small>" in pane and "<small>Member</small>" not in pane and "<small>Coach</small>" not in pane and "Cleared" not in pane


def test_check_in_button_on_the_practice_page_checks_the_person_in():
    """Eli, Dec 18: tapping Check in on a row of People (or Manage practice › Check in) showed 400 Bad Request: the
    row's form posted to the practice page. It posts to the check-in route and comes back to the same view."""
    pid = PIDS[0]
    real = A.checkin_card
    def quick(*a, **k):  # Ana stands in for a cleared, covered person (a member): her row gets the Check in button
        c = real(*a, **k)
        if c["id"] == IDS["Ana"] and not c["checked"]: c.update(quick=True, sheet=False)
        return c
    A.checkin_card = quick
    try:
        for view, back in (("tab=people", "tab=people#pqTabs"), ("view=checkin", "view=checkin")):
            pia = _as(IDS["Pia"])
            html = pia.get("/practices/%d?%s" % (pid, view)).get_data(as_text=True)
            form = re.search(r'<form method=post action="([^"]+)" class=rg-ckform>(.*?)</form>', html)
            assert form, view
            action = form.group(1).replace("&amp;", "&")
            assert action.startswith("/admin?"), action
            data = {k: v.replace("&amp;", "&") for k, v in re.findall(r'name=(\w+) value="?([^" >]*)"?', form.group(2))}
            assert data["member_id"] == str(IDS["Ana"]), data
            r = pia.post(action, data=data)
            assert r.status_code == 302 and r.headers["Location"].endswith("/practices/%d?%s" % (pid, back)), (view, r.status_code)
            with A.app.app_context():
                here = A.db().execute("SELECT 1 FROM checkins WHERE member_id=? AND practice_date=?", (IDS["Ana"], TODAY)).fetchone()
            _undo(IDS["Ana"])
            assert here, view
    finally:
        A.checkin_card = real


def test_a_coach_who_didnt_answer_reads_as_going_on_check_in_rows():
    """Eli, Dec 18: "Fix the coach label". Coaches count as going, so a coach's check-in row never reads "Didn’t say
    Going"; on People it is their role and clearance (A1 376:10484, "Coach · Cleared")."""
    pid = PIDS[1]  # Pia coaches it; nobody has answered
    with A.app.app_context():
        d = A.db(); d.execute("DELETE FROM rsvps WHERE practice_id=?", (pid,)); d.commit()
    cora = _as(IDS["Cora"])
    for url in ("/practices/%d?tab=people" % pid, "/practices/%d?view=checkin" % pid, "/admin?date=%s&ev=p-%d" % (TODAY, pid)):
        html = cora.get(url).get_data(as_text=True)
        lines = [x for x in re.findall(r"<b>Pia Ck</b><small>([^<]*)</small>", html) if x != "Coach"]  # not the N coaching row
        assert lines and not any("say Going" in x or "first visit" in x for x in lines), (url, lines)
        if "tab=people" in url:
            assert "Coach · Cleared" in lines, lines  # role and clearance, no plan


def test_chat_opens_in_place_like_the_frame():
    """Eli, Dec 18 (D-163, D-164): links into a practice's Chat carry no jump; Chat is a messaging screen with the tabs at
    the top, the messages scrolling on their own and the composer at the bottom. The other tabs still jump up (D-101)."""
    pid = PIDS[0]
    page = _as(IDS["Ana"]).get("/practices/%d?tab=chat" % pid).get_data(as_text=True)
    links = re.findall(r'href="(/practices/\d+\?tab=chat[^"]*)"', page)
    assert links and not any("#" in u for u in links), links  # the Chat tab, the week strip and its arrows
    for tab in ("overview", "people", "rides"):
        assert 'href="/practices/%d?tab=%s#pqTabs"' % (pid, tab) in page
    home = _as(IDS["Ana"]).get("/home").get_data(as_text=True) + _as(IDS["Ana"]).get("/chat").get_data(as_text=True)
    assert "tab=chat#pqTabs" not in home
    css = A.ui.APP_CSS
    # D-164: Chat is a messaging screen: the card steps aside, the page doesn't scroll, the messages do
    assert ".pq>:not(.pqtabs):not(script):not(dialog){display:none}" in css
    assert "html:has(body.practicepage:not(.editor) .pqchat),body.practicepage:not(.editor):has(.pqchat){height:100dvh;overflow:hidden}" in css
    assert "html body .pqchat #chat{flex:1;min-height:0;overflow-x:hidden;overflow-y:auto;" in css
    assert "html body .pqchat .composer{position:static;z-index:auto;flex:none;" in css
