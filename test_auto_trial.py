"""D-114: a Free trial set to "Start at their first Going" starts on its own at a new member's first Going.
No plan list, no insurance number until it ends, a toast with the end date, and the trial on Me.
Run: python3 -m pytest -q test_auto_trial.py"""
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
import sportspay


def csrf(browser):
    html = browser.get("/profile").get_data(as_text=True)
    return re.search(r'name=csrf value="([^"]+)"', html).group(1)


def join(browser, first, last, email):
    page = browser.get("/join").get_data(as_text=True)
    token = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    browser.post("/join", data=dict(birth_date="1990-03-04", csrf=token, first=first, last=last, email=email, phone="555-0100"))


_N = [0]


def _setup(auto):
    _N[0] += 1
    with A.app.app_context():
        d = A.db()
        clubadmin._ensure_pass_columns(d)
        d.execute("UPDATE payment_plans SET active=0 WHERE kind='trial'")
        d.execute("""INSERT INTO payment_plans(name, kind, active, length_mode, length_days, audience, offer_code, auto_start, activities, archived, sports, notes)
            VALUES('Water Polo 2-Week Free Trial','trial',1,'',0,'new','none',?, 'practice',0,'','')""", (1 if auto else 0,))
        sportspay.set_require_rsvp(d, True)
        day = (A.today_pt() + dt.timedelta(days=3)).isoformat()
        pid = d.execute("""INSERT INTO practices(date,start,end,location,activity_type,sport)
            VALUES(?,?,?,?,?,?)""", (day, "19:00", "20:30", "Trial Pool %d" % _N[0], "practice", "Water Polo")).lastrowid
        d.commit()
        return pid


def _teardown():
    with A.app.app_context():
        d = A.db()
        sportspay.set_require_rsvp(d, False)
        d.execute("DELETE FROM payment_plans WHERE name='Water Polo 2-Week Free Trial'")
        d.commit()


def test_first_going_starts_the_trial_without_plans_or_a_number():
    pid = _setup(auto=True)
    try:
        new = A.app.test_client()
        join(new, "Tia", "Trial", "tia.trial@example.com")
        with A.app.app_context():
            mid = A.db().execute("SELECT id FROM members WHERE email='tia.trial@example.com'").fetchone()["id"]
            A.flows2.accept_waiver(A.db(), mid, "Tia Trial", pid)
            A.db().commit()
        r = new.post("/practices", data={"csrf": csrf(new), "action": "going", "pid": pid})
        assert r.status_code == 302 and "/participate" not in r.headers["Location"] and "/signup" not in r.headers["Location"]
        with A.app.app_context():
            d = A.db()
            assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, mid)).fetchone()["going"] == 1
            started = d.execute("SELECT trial_acknowledged_at FROM members WHERE id=?", (mid,)).fetchone()[0]
        assert started[:10] == A.today_pt().isoformat()
        ends = A.fmt_md((A.today_pt() + dt.timedelta(days=14)).isoformat())
        page = new.get(r.headers["Location"]).get_data(as_text=True)
        assert "Going · 2-week free trial started, through %s" % ends in page
        assert "Trial · expires in" in new.get("/profile").get_data(as_text=True)
    finally:
        _teardown()


def test_waiver_is_still_signed_first_then_the_trial_toast():
    pid = _setup(auto=True)
    try:
        with A.app.app_context():
            A.flows2.save_waiver(A.db(), True, "Club liability waiver", "I accept the risks.", "", False, "test")
            A.db().commit()
        new = A.app.test_client()
        join(new, "Wes", "Waiver", "wes.waiver@example.com")
        r = new.post("/practices", data={"csrf": csrf(new), "action": "going", "pid": pid})
        assert "/practices/%d/signup" % pid in r.headers["Location"]
        sheet = new.get(r.headers["Location"]).get_data(as_text=True)
        assert 'name=usawp_number' not in sheet and "No number yet" not in sheet  # the trial covers them; waiver only
        done = new.post(r.headers["Location"], data={"csrf": csrf(new), "agree": "1", "typed_name": "Wes Waiver"})
        assert "/participate" not in done.headers["Location"]
        assert "free trial started" in new.get(done.headers["Location"]).get_data(as_text=True)
    finally:
        _teardown()


def test_off_keeps_the_plan_choice():
    pid = _setup(auto=False)
    try:
        new = A.app.test_client()
        join(new, "Otto", "Off", "otto.off@example.com")
        with A.app.app_context():
            mid = A.db().execute("SELECT id FROM members WHERE email='otto.off@example.com'").fetchone()["id"]
            A.db().execute("UPDATE members SET usawp_number='1234567' WHERE id=?", (mid,))
            A.flows2.accept_waiver(A.db(), mid, "Otto Off", pid)
            A.db().commit()
        r = new.post("/practices", data={"csrf": csrf(new), "action": "going", "pid": pid})
        assert "/participate" in r.headers["Location"]
        with A.app.app_context():
            assert not A.db().execute("SELECT trial_acknowledged_at FROM members WHERE id=?", (mid,)).fetchone()[0]
    finally:
        _teardown()


def test_a_returning_member_gets_no_trial():
    pid = _setup(auto=True)
    try:
        old = A.app.test_client()
        join(old, "Ray", "Regular", "ray.regular@example.com")
        with A.app.app_context():
            d = A.db()
            mid = d.execute("SELECT id FROM members WHERE email='ray.regular@example.com'").fetchone()["id"]
            past = d.execute("INSERT INTO practices(date,start,end,location,activity_type,sport) VALUES(?,?,?,?,?,?)",
                             ((A.today_pt() - dt.timedelta(days=20)).isoformat(), "19:00", "20:30", "Old Pool", "practice", "Water Polo")).lastrowid
            d.execute("INSERT INTO rsvps(practice_id,member_id,going) VALUES(?,?,1)", (past, mid))
            d.execute("UPDATE members SET usawp_number='1234567' WHERE id=?", (mid,))
            A.flows2.accept_waiver(d, mid, "Ray Regular", pid)
            d.commit()
        r = old.post("/practices", data={"csrf": csrf(old), "action": "going", "pid": pid})
        assert "/participate" in r.headers["Location"]
    finally:
        _teardown()


def test_editor_offers_the_switch_for_day_based_trials():
    with A.app.test_request_context("/manage/club/plans"):
        html = str(A.plan_editor_html(A.db(), None, "trial"))
    assert 'name="auto_start"' in html and "Start at their first Going" in html
    assert re.search(r'data-when="trial_len" data-in="days,insurance"><label class="rg-toggle plain"><span><b>Start at their first Going', html)
