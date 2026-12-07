"""Cancelling a Lineup event from its page: a reason is required, it shows on the event, and the club is emailed."""
import datetime as dt
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "lc.admin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A


def csrf(browser, path):
    return re.search(r'name=csrf value="([^"]+)"', browser.get(path).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="555-0100"))
    return c


def test_cancel_with_reason_emails_the_club():
    admin = join("Eli", "Admin", "lc.admin@example.com")
    member = join("Ada", "Swim", "lc.member@example.com")
    join("Bo", "Quiet", "lc.quiet@example.com")
    day = (dt.date.today() + dt.timedelta(days=5)).isoformat()
    with A.app.app_context():
        d = A.db()
        A.lineup_event_row(d, 0)  # makes sure the Lineup columns exist
        eid = d.execute("INSERT INTO lineup_events(kind, title, date, venue, status) VALUES('Clinic', 'Spring Clinic', ?, 'Belmont Pool', 'published')", (day,)).lastrowid
        d.execute("UPDATE members SET lineup_email=0 WHERE email='lc.quiet@example.com'")
        d.commit()
    page = admin.get("/lineup/%d" % eid).get_data(as_text=True)
    assert "Cancel event" in page and 'id="cancelSheet"' in page
    assert 'id="cancelSheet"' not in member.get("/lineup/%d" % eid).get_data(as_text=True)
    # A member can't cancel.
    assert member.post("/lineup/%d" % eid, data={"csrf": csrf(member, "/lineup/%d" % eid), "action": "cancel_event", "reason": "x", "email": "1"}).status_code == 403
    # No reason, no cancel.
    admin.post("/lineup/%d" % eid, data={"csrf": csrf(admin, "/lineup/%d" % eid), "action": "cancel_event", "reason": " ", "email": "1"})
    with A.app.app_context():
        assert A.db().execute("SELECT status FROM lineup_events WHERE id=?", (eid,)).fetchone()[0] == "published"
    sent = []
    real = A.send_email
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, text, html))
    try:
        admin.post("/lineup/%d" % eid, data={"csrf": csrf(admin, "/lineup/%d" % eid), "action": "cancel_event",
                                             "reason": "The pool closed for repairs.", "email": "1"})
    finally:
        A.send_email = real
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT status, cancel_reason FROM lineup_events WHERE id=?", (eid,)).fetchone()
        assert row["status"] == "canceled" and row["cancel_reason"] == "The pool closed for repairs."
        log = d.execute("SELECT kind, sent FROM lineup_emails WHERE event_id=?", (eid,)).fetchone()
        assert log["kind"] == "cancelled" and log["sent"] == 2
    to = sorted(s[0] for s in sent)
    assert to == ["lc.admin@example.com", "lc.member@example.com"]          # opted-out member skipped
    assert all("Cancelled: Spring Clinic" in s[1] and "The pool closed for repairs." in s[2] and "Event cancelled." in s[3] for s in sent)
    page = member.get("/lineup/%d" % eid).get_data(as_text=True)
    assert "The pool closed for repairs." in page
    assert 'id="cancelSheet"' not in admin.get("/lineup/%d" % eid).get_data(as_text=True)   # already cancelled


def test_cancel_without_email():
    admin = A.app.test_client()
    with A.app.app_context():
        d = A.db()
        mid = d.execute("SELECT id FROM members WHERE email='lc.admin@example.com'").fetchone()[0]
        day = (dt.date.today() + dt.timedelta(days=6)).isoformat()
        eid = d.execute("INSERT INTO lineup_events(kind, title, date, status) VALUES('Social', 'Beach Day', ?, 'published')", (day,)).lastrowid
        d.commit()
    with admin.session_transaction() as s:
        s["mid"] = mid
    sent = []
    real = A.send_email
    A.send_email = lambda *a, **k: sent.append(a)
    try:
        admin.post("/lineup/%d" % eid, data={"csrf": csrf(admin, "/lineup/%d" % eid), "action": "cancel_event", "reason": "Rain."})
    finally:
        A.send_email = real
    assert sent == []
    with A.app.app_context():
        assert A.db().execute("SELECT status FROM lineup_events WHERE id=?", (eid,)).fetchone()[0] == "canceled"
