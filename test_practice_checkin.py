"""Eli, Dec 18, 2026: a practice's Manage practice › Check in (A1 365:16433) carries the Check-in design for whoever can
check in (Checked in · Trial, Cleared, Not cleared; Not checked in · Going; Add someone who's here), with the same
slide-up as Check-in. Once the practice has ended, a name opens the standard person sheet (Eli, Dec 15). Members see
names and roles only, on People.
Run: .venv/bin/python -m pytest -q test_practice_checkin.py"""
import datetime as dt
import re

import test_coach_checkin as T

A = T.A


def _practice(days, place):
    with A.app.app_context():
        d = A.db()
        day = (A.today_pt() + dt.timedelta(days=days)).isoformat()
        d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?, '18:00', '19:30', ?, 'Running')", (day, place))
        pid = d.execute("SELECT max(id) FROM practices").fetchone()[0]
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?, ?, 1)", (pid, T.IDS["Ana"]))
        d.commit()
        return pid, day


def _block(html):
    i = html.index("class=pqck")
    return html[i:html.index("<form", i)]


def test_coaches_get_the_two_sections_and_the_slide_up():
    pid, day = _practice(1, "Gym A")
    html = T._as(T.IDS["Cora"]).get("/practices/%d?view=checkin" % pid).get_data(as_text=True)
    block = _block(html)
    assert "Checked in · 0" in block and "No one is checked in yet." in block
    assert "Not checked in · 1" in block and "Going · 1" in block and "Ana Ck" in block
    # Ana isn't cleared: the name opens the slide-up (no Check in button), which asks how she's here
    assert "data-ckflag" in block and 'aria-label="Check in Ana Ck"' not in block
    flag = re.search(r"data-ckflag='([^']+)'", block).group(1)
    assert "&#34;visit&#34;: true" in flag and "ck=%s" % day in flag
    assert 'id="ckSheet"' in html and "Add someone who&#39;s here" in html and 'name=view value=checkin' in html
    for words in ("Paid drop-in", "Visitor", "Paid member", "See full profile"):
        assert words in html, words


def test_after_the_practice_a_name_opens_the_standard_person_sheet():
    pid, _ = _practice(-1, "Gym B")
    block = _block(T._as(T.IDS["Cora"]).get("/practices/%d?view=checkin" % pid).get_data(as_text=True))
    assert 'href="/chat/person/%d" data-push' % T.IDS["Ana"] in block and "data-ckflag" not in block


def test_members_see_names_and_roles_only():
    pid, _ = _practice(1, "Gym C")
    html = T._as(T.IDS["Max"]).get("/practices/%d?tab=people" % pid).get_data(as_text=True)
    assert "1 going" in html and "Ana Ck" in html and ">Member<" in html
    for hidden in ('id="ckSheet"', "data-ckflag", "Not cleared", "SafeSport", "Not checked in"):
        assert hidden not in html, hidden


def test_checking_in_from_the_practice_stays_on_it_and_keeps_paid_member():
    pid, day = _practice(1, "Gym D")
    c = T._as(T.IDS["Cora"])
    back = "/practices/%d?view=checkin" % pid
    page = c.get("/practices/%d?view=checkin" % pid).get_data(as_text=True)
    token = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    r = c.post("/admin?date=%s&ev=p-%d" % (day, pid), data={"csrf": token, "member_id": T.IDS["Ana"], "date": day,
                                                           "ev": "p-%d" % pid, "visit": "member", "back": back})
    assert r.status_code == 302 and r.headers["Location"].endswith(back), r.headers.get("Location")
    with A.app.app_context():
        assert A.db().execute("SELECT visit FROM checkins WHERE member_id=? AND practice_date=?", (T.IDS["Ana"], day)).fetchone()[0] == "member"
    block = _block(c.get("/practices/%d?view=checkin" % pid).get_data(as_text=True))
    assert "Checked in · 1" in block and "Everyone going is checked in." in block
    # A back link off the site is ignored
    r = c.post("/admin?date=%s&ev=p-%d" % (day, pid), data={"csrf": token, "member_id": T.IDS["Ana"], "date": day,
                                                           "ev": "p-%d" % pid, "back": "//evil.example/x"})
    assert "evil" not in (r.headers.get("Location") or "")
    T._undo(T.IDS["Ana"])
