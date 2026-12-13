"""D-118: People over time. Inactive (not counted, still in chats), Removed (off the team, can rejoin), Banned
(can't join again), Never mark inactive, set per sport. Run: python3 -m pytest -q test_people_status.py"""
import datetime as dt
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "eli@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin
import peoplestatus

TODAY = A.today_pt()


def token(b, path="/profile"):
    return re.search(r'name=csrf value="([^"]+)"', b.get(path).get_data(as_text=True)).group(1)


def join(b, first, last, email, phone="555-0100"):
    page = b.get("/join").get_data(as_text=True)
    t = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    return b.post("/join", data=dict(birth_date="1990-03-04", csrf=t, first=first, last=last, email=email, phone=phone))


_ADMIN = []


def admin():
    if not _ADMIN:
        b = A.app.test_client()
        join(b, "Eli", "Admin", "eli@example.com", "555-0199")
        _ADMIN.append(b)
    return _ADMIN[0]


def mid_of(email):
    with A.app.app_context():
        return A.db().execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]


_N = [0]


def went(mid, days_ago, sport="Open Water Swimming"):
    _N[0] += 1
    with A.app.app_context():
        d = A.db()
        day = (TODAY - dt.timedelta(days=days_ago)).isoformat()
        pid = d.execute("INSERT INTO practices(date,start,end,location,activity_type,sport) VALUES(?,?,?,?,?,?)",
                        (day, "07:00", "08:00", "Beach %s-%s" % (days_ago, _N[0]), "practice", sport)).lastrowid
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, mid))
        d.commit()


def status(mid):
    with A.app.app_context():
        r = A.db().execute("SELECT team_status, joined FROM members WHERE id=?", (mid,)).fetchone()
        return (r["team_status"] or "active"), r["joined"]


def test_sport_rules_page_saves_both_removal_options():
    b = admin()
    path = "/manage/club/programs/open-water/people-over-time"
    page = b.get(path).get_data(as_text=True)
    assert "Mark inactive after" in page and "After days without a session" in page and "On a set date each year" in page
    assert "Never mark inactive" in page
    r = b.post(path, data={"csrf": token(b, path), "inactive_days": "120", "remove_rule": "days", "remove_days": "60"})
    assert "/people-over-time" in r.headers["Location"]  # removal can't be sooner than inactive
    b.post(path, data={"csrf": token(b, path), "inactive_days": "120", "remove_rule": "date", "remove_date": "2027-01-01"})
    with A.app.app_context():
        p = clubadmin.program_by_slug(A.db(), "open-water")
        assert (p["inactive_days"], p["remove_rule"], p["remove_date"]) == (120, "date", "01-01")
        assert peoplestatus.rule_text(p) == "Inactive after 120 days · removed on Jan 1"
    b.post(path, data={"csrf": token(b, path), "inactive_days": "120", "remove_rule": "days", "remove_days": "365"})
    hub = b.get("/manage/club/programs/open-water").get_data(as_text=True)
    assert "People over time" in hub and "Inactive after 120 days · removed after 1 year" in hub


def test_daily_pass_marks_inactive_removes_and_skips_the_never_list():
    for who in ("old", "recent", "never", "gone", "paid"):
        join(A.app.test_client(), who.title(), "Swimmer", "%s@example.com" % who, "555-01%02d" % len(who))
    old, recent, never, gone, paid = (mid_of("%s@example.com" % w) for w in ("old", "recent", "never", "gone", "paid"))
    went(old, 130); went(recent, 10); went(never, 130); went(gone, 400); went(paid, 130)
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET never_inactive=1 WHERE id=?", (never,))
        plan = d.execute("INSERT INTO payment_plans(name, kind, active) VALUES('Open Water Monthly','monthly',1)").lastrowid
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status, paid_through) VALUES(?,?, 'active', ?)",
                  (paid, plan, (TODAY + dt.timedelta(days=20)).isoformat()))
        d.execute("DELETE FROM club_meta WHERE key='people_status_last'")
        d.commit()
        counts = A.run_people_status(d)
        assert A.run_people_status(d) is None  # once a day
    assert counts["inactive"] == 1 and counts["removed"] == 1
    assert status(old) == ("inactive", 1)       # still on the team and in chats
    assert status(recent) == ("active", 1)
    assert status(never) == ("active", 1)       # the never list
    assert status(paid) == ("active", 1)        # a plan keeps them active
    assert status(gone) == ("removed", 0)       # off the team
    with A.app.app_context():
        d = A.db()
        pid = d.execute("SELECT id FROM practices WHERE location LIKE 'Beach 10-%'").fetchone()[0]
        A.price_session(d, old, pid, "going")   # Going brings them back
        d.commit()
    assert status(old) == ("active", 1)


def test_set_date_removes_people_already_inactive():
    join(A.app.test_client(), "Date", "Swimmer", "date@example.com", "555-0177")
    mid = mid_of("date@example.com")
    went(mid, 200)
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE programs SET remove_rule='date', remove_date=? WHERE slug='open-water'", (TODAY.strftime("%m-%d"),))
        peoplestatus.set_status(d, mid, "inactive", TODAY - dt.timedelta(days=30))
        counts = peoplestatus.run(d, TODAY.isoformat(), (TODAY - dt.timedelta(days=1)).isoformat())
        d.execute("UPDATE programs SET remove_rule='days', remove_date='' WHERE slug='open-water'")
        d.commit()
    assert counts["removed"] >= 1 and status(mid) == ("removed", 0)


def test_participants_counts_and_filters():
    b = admin()
    join(A.app.test_client(), "Ivy", "Idle", "ivy@example.com", "555-0122")
    join(A.app.test_client(), "Nell", "Never", "nell@example.com", "555-0123")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET team_status='inactive' WHERE email='ivy@example.com'")
        d.execute("UPDATE members SET never_inactive=1 WHERE email='nell@example.com'")
        d.commit()
        active_n = d.execute("SELECT COUNT(*) FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(team_status,'')=''").fetchone()[0]
    page = b.get("/members").get_data(as_text=True)
    assert "%d active people" % active_n in page
    assert "Inactive · " in page and "Never inactive · " in page and "Banned · " in page
    assert "Ivy Idle" not in page  # inactive people aren't counted or listed by default
    inactive = b.get("/members?status=inactive").get_data(as_text=True)
    assert "Ivy Idle" in inactive and "Nell Never" not in inactive
    never = b.get("/members?status=never").get_data(as_text=True)
    assert "Nell Never" in never and "Ivy Idle" not in never


def test_person_sheet_ban_blocks_joining_and_signing_in():
    b = admin()
    victim = A.app.test_client()
    join(victim, "Bea", "Banned", "bea@example.com", "555-0144")
    mid = mid_of("bea@example.com")
    sheet = b.get("/chat/person/%d?sheet=1" % mid).get_data(as_text=True)
    assert "Team status" in sheet and "Never mark inactive" in sheet and "Remove from team" in sheet and ">Ban<" in sheet
    b.post("/members/%d/status" % mid, data={"csrf": token(b), "action": "ban"})
    assert status(mid) == ("banned", 0)
    assert victim.get("/practices").headers["Location"].endswith("/login")  # the open session ends
    again = A.app.test_client()
    join(again, "Bea", "Again", "bea.new@example.com", "(555) 0144")  # same phone, new email
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM members WHERE email='bea.new@example.com'").fetchone() is None
        before = A.db().execute("SELECT COUNT(*) FROM login_tokens WHERE member_id=?", (mid,)).fetchone()[0]
    again.post("/login", data={"email": "bea@example.com", "csrf": token(again, "/login")})
    with A.app.app_context():
        assert A.db().execute("SELECT COUNT(*) FROM login_tokens WHERE member_id=?", (mid,)).fetchone()[0] == before
    banned = b.get("/members?status=banned").get_data(as_text=True)
    assert "Bea Banned" in banned
    b.post("/members/%d/status" % mid, data={"csrf": token(b), "action": "unban"})
    assert status(mid) == ("removed", 0)


def test_removed_person_rejoins_by_signing_in():
    b = admin()
    p = A.app.test_client()
    join(p, "Ray", "Rejoin", "ray@example.com", "555-0155")
    mid = mid_of("ray@example.com")
    b.post("/members/%d/status" % mid, data={"csrf": token(b), "action": "remove"})
    assert status(mid) == ("removed", 0)
    with A.app.test_request_context("/"):
        A.auth_destination(mid)
    assert status(mid) == ("active", 1)


def test_never_switch_on_the_sheet():
    b = admin()
    mid = mid_of("old@example.com")
    b.post("/members/%d/status" % mid, data={"csrf": token(b), "action": "never", "on": "1"})
    with A.app.app_context():
        r = A.db().execute("SELECT never_inactive, team_status FROM members WHERE id=?", (mid,)).fetchone()
    assert r["never_inactive"] == 1 and (r["team_status"] or "") == ""
