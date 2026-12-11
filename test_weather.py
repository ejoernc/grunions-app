"""Weather tracking: off until an admin turns it on in Manage › Tools. Then severe weather near a practice's own
location becomes one request from Regulars to that sport's coaches, with cancel / email / post actions."""
import datetime as dt
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "wx.admin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A
import weather

UTC = dt.timezone.utc


def client():
    return A.app.test_client()


def csrf(browser, path):
    return re.search(r'name=csrf value="([^"]+)"', browser.get(path).get_data(as_text=True)).group(1)


def join(browser, first, last, email):
    return browser.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(browser, "/join"), first=first, last=last, email=email, phone="555-0100"))


def test_hazards_reads_alerts_and_forecast_in_the_window():
    start = dt.datetime(2026, 12, 2, 3, 0, tzinfo=UTC)
    end = start + dt.timedelta(minutes=90)
    alerts = [{"event": "Severe Thunderstorm Warning", "headline": "until 8 PM", "starts": start - dt.timedelta(hours=1), "ends": end},
              {"event": "Frost Advisory", "headline": "", "starts": None, "ends": None},
              {"event": "Heat Advisory", "headline": "", "starts": end + dt.timedelta(hours=5), "ends": None}]
    periods = [{"start": start, "end": start + dt.timedelta(hours=1), "text": "Chance Showers And Thunderstorms", "temp_f": 70, "wind_mph": 30},
               {"start": end + dt.timedelta(hours=3), "end": end + dt.timedelta(hours=4), "text": "Thunderstorms", "temp_f": 99, "wind_mph": 0}]
    keys = [h[0] for h in weather.hazards(0, 0, start, end, alerts=alerts, periods=periods)]
    assert keys == ["alert:Severe Thunderstorm Warning", "storms", "wind"]


def _setup():
    admin, coach, member = client(), client(), client()
    join(admin, "Eli", "Admin", "wx.admin@example.com")
    join(coach, "Nia", "Coach", "wx.coach@example.com")
    join(member, "Ada", "Swim", "wx.member@example.com")
    join(client(), "Bo", "Past", "wx.bo@example.com")
    join(client(), "Cy", "Other", "wx.cy@example.com")
    now = dt.datetime.now(UTC)
    start = (now + dt.timedelta(hours=3)).astimezone(A.PT)
    with A.app.app_context():
        d = A.db()
        import clubadmin
        clubadmin.ensure(d)
        d.execute("UPDATE members SET role='coach' WHERE email='wx.coach@example.com'")
        nia = d.execute("SELECT id FROM members WHERE email='wx.coach@example.com'").fetchone()[0]
        ada = d.execute("SELECT id FROM members WHERE email='wx.member@example.com'").fetchone()[0]
        program = d.execute("SELECT id, slug, name FROM programs WHERE slug='water-polo'").fetchone()
        d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (program["id"], nia))
        pid = d.execute("""INSERT INTO practices(date, start, end, location, lat, lng, sport) VALUES(?,?,?,?,?,?,?)""",
                        (start.date().isoformat(), start.strftime("%H:%M"), (start + dt.timedelta(minutes=90)).strftime("%H:%M"),
                         "Marina High School", 33.73, -118.03, program["name"])).lastrowid
        nopin = d.execute("INSERT INTO practices(date, start, end, location) VALUES(?,?,?,?)",
                          (start.date().isoformat(), "05:00" if start.hour > 6 else "23:00", "06:00" if start.hour > 6 else "23:30", "Somewhere Pool")).lastrowid
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, ada))
        bo = d.execute("SELECT id FROM members WHERE email='wx.bo@example.com'").fetchone()[0]
        cy = d.execute("SELECT id FROM members WHERE email='wx.cy@example.com'").fetchone()[0]
        past = (start.date() - dt.timedelta(days=10)).isoformat()
        p1 = d.execute("INSERT INTO practices(date, start, end, location, sport) VALUES(?,?,?,?,?)", (past, "19:00", "20:30", "Pool", program["name"])).lastrowid
        p2 = d.execute("INSERT INTO practices(date, start, end, location, sport) VALUES(?,?,?,?,?)", (past, "19:00", "20:30", "Track", "Running")).lastrowid
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (p1, bo))
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (p2, cy))
        d.commit()
    return admin, coach, member, pid, now


def test_weather_flow():
    admin, coach, member, pid, now = _setup()
    storm = lambda *a: [("alert:Severe Thunderstorm Warning", "Severe Thunderstorm Warning", "until 8 PM")]
    with A.app.app_context():
        d = A.db()
        # Off by default: nothing checked.
        assert A.run_weather_check(d, now, lookup=storm) == 0
        assert not d.execute("SELECT 1 FROM club_requests WHERE topic='weather'").fetchone()
    # Tools row and toggle.
    assert "Weather tracking" in admin.get("/manage/area/tools").get_data(as_text=True)
    page = admin.get("/manage/tools/weather").get_data(as_text=True)  # A9 · Tools · Weather tracking (81:33222)
    assert "Severe weather near practices goes to that sport’s coaches" in page and "How it works" in page and not re.search(r'name="?enabled"?[^>]*checked', page)
    page = admin.get("/manage/tools/weather?classic=1").get_data(as_text=True)
    assert "Off — nothing is checked" in page
    admin.post("/manage/tools/weather", data={"csrf": csrf(admin, "/manage/tools/weather"), "enabled": "1"}, headers={"X-Autosave": "1"})
    page = admin.get("/manage/tools/weather?classic=1").get_data(as_text=True)
    assert "On — checking every 30 minutes" in page and "Marina High School" in page
    assert re.search(r'name="?enabled"?[^>]*checked', admin.get("/manage/tools/weather").get_data(as_text=True))
    assert member.get("/manage/tools/weather").status_code in (302, 403)
    with A.app.app_context():
        d = A.db()
        assert A.run_weather_check(d, now, lookup=storm) == 1
        assert A.run_weather_check(d, now, lookup=storm) == 0          # same hazard: no repeat
        req = d.execute("SELECT * FROM club_requests WHERE topic='weather'").fetchone()
        assert req["practice_id"] == pid and req["sport"] == "water-polo" and req["audience"] == "coaches"
        bot = d.execute("SELECT * FROM members WHERE id=?", (req["member_id"],)).fetchone()
        assert bot["first"] == "Regulars" and bot["role"] == "system"
        both = lambda *a: storm() + [("heat", "Extreme heat in the forecast", "99°F during practice")]
        nudges = []; real_nudge = A._nudge_staff; A._nudge_staff = lambda *a: nudges.append(a)
        try: assert A.run_weather_check(d, now, lookup=both) == 0      # added quietly, no second notification
        finally: A._nudge_staff = real_nudge
        assert nudges == []
        assert d.execute("SELECT COUNT(*) FROM club_requests WHERE topic='weather'").fetchone()[0] == 1
        assert d.execute("SELECT COUNT(*) FROM messages WHERE channel=?", ("req:%d" % req["id"],)).fetchone()[0] == 2
        rid = req["id"]
    # Everyone sees it on the practice page, with no decision yet.
    pg = member.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Severe weather possible · 2 alerts" in pg and "Severe Thunderstorm Warning" in pg and "Extreme heat" in pg
    assert "haven&#39;t decided yet" in pg or "haven't decided yet" in pg
    # The coach sees it, from Regulars, with the three actions; the member doesn't.
    thread = coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assert "Regulars" in thread and "Cancel practice" not in thread and "Email Water Polo · 2" in thread and "Post in #everyone" in thread
    assert "/practices/%d#cancel" % pid not in thread          # Nia coaches but isn't an admin: can't cancel
    assert "/practices/%d#cancel" % pid in admin.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assert member.get("/chat?c=req:%d" % rid).status_code in (302, 403) or "Severe Thunderstorm" not in member.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    sent = []
    real_send, real_ready, real_thread = A.send_email, A.smtp_ready, A.threading.Thread
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, html))
    A.smtp_ready = lambda: True
    class _Now:
        def __init__(self, target=None, daemon=None): self.t = target
        def start(self): self.t()
    A.threading.Thread = _Now
    try:
        r = coach.post("/weather/%d/email" % rid, data={"csrf": csrf(coach, "/chat?c=req:%d" % rid), "message": "Watching the storm. Update by 5 PM."}, follow_redirects=True)
    finally:
        A.send_email, A.smtp_ready, A.threading.Thread = real_send, real_ready, real_thread
    assert r.status_code == 200
    assert sorted(s[0] for s in sent) == ["wx.bo@example.com", "wx.member@example.com"] and sent[0][1].startswith("Weather update:") and "Update by 5 PM" in sent[0][2]
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT status FROM club_requests WHERE id=?", (rid,)).fetchone()[0] == "resolved"
    assert "Practice is still on for now" in member.get("/practices/%d" % pid).get_data(as_text=True)


def test_post_and_cancel_close_the_request():
    with A.app.app_context():
        d = A.db()
        pid = d.execute("SELECT id FROM practices WHERE location='Marina High School'").fetchone()[0]
        now = dt.datetime.now(UTC)
        # Already resolved in test_weather_flow: a new hazard adds to the page, no new request, no reopening.
        assert A.run_weather_check(d, now, lookup=lambda *a: [("wind", "High wind in the forecast", "30 mph")]) == 0
        assert d.execute("SELECT COUNT(*) FROM club_requests WHERE topic='weather'").fetchone()[0] == 1
        assert not d.execute("SELECT 1 FROM club_requests WHERE topic='weather' AND status='open'").fetchone()
        d.execute("DELETE FROM weather_flags"); d.execute("DELETE FROM club_requests WHERE topic='weather'"); d.commit()
        A.run_weather_check(d, now, lookup=lambda *a: [("wind", "High wind in the forecast", "30 mph")])
        rid = d.execute("SELECT id FROM club_requests WHERE topic='weather' AND status='open'").fetchone()[0]
    coach = client()
    with A.app.app_context():
        nia = A.db().execute("SELECT id FROM members WHERE email='wx.coach@example.com'").fetchone()[0]
    with coach.session_transaction() as s:
        s["mid"] = nia
    thread = coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assert "Post in #everyone" in thread and "name=channel value=\"team\"" in thread and "<select name=channel" not in thread
    r = coach.post("/weather/%d/post" % rid, data={"csrf": csrf(coach, "/chat?c=req:%d" % rid), "message": "Wind heads-up for tonight."}, follow_redirects=True)
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO chat_channels(slug, title, kind) VALUES('polo','polo','official')"); d.commit()
        d.execute("DELETE FROM weather_flags"); d.execute("DELETE FROM club_requests WHERE topic='weather'"); d.commit()
        A.run_weather_check(d, dt.datetime.now(UTC), lookup=lambda *a: [("storms", "Thunderstorms in the forecast", "")])
        rid3 = d.execute("SELECT id FROM club_requests WHERE topic='weather' AND status='open'").fetchone()[0]
    thread = coach.get("/chat?c=req:%d" % rid3).get_data(as_text=True)
    assert "Post in a channel" in thread and "<option value=\"ch:polo\">#polo</option>" in thread
    coach.post("/weather/%d/post" % rid3, data={"csrf": csrf(coach, "/chat?c=req:%d" % rid3), "message": "Storms tonight.", "channel": "ch:polo"})
    assert coach.post("/weather/%d/post" % rid3, data={"csrf": csrf(coach, "/chat?c=req:%d" % rid3), "message": "x", "channel": "dm:1:2"}).status_code in (400, 403)
    assert r.status_code == 200
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT 1 FROM messages WHERE channel='team' AND body='Wind heads-up for tonight.'").fetchone()
        assert d.execute("SELECT 1 FROM messages WHERE channel='ch:polo' AND body='Storms tonight.'").fetchone()
        assert d.execute("SELECT status FROM club_requests WHERE id=?", (rid,)).fetchone()[0] == "resolved"
        p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        d.execute("DELETE FROM weather_flags"); d.execute("DELETE FROM club_requests WHERE topic='weather'"); d.commit()
        A.run_weather_check(d, dt.datetime.now(UTC), lookup=lambda *a: [("heat", "Extreme heat in the forecast", "")])
        rid2 = d.execute("SELECT id FROM club_requests WHERE topic='weather' AND status='open'").fetchone()[0]
        with A.app.test_request_context("/"):
            A.weather_close_for_cancelled(d, p, d.execute("SELECT * FROM members WHERE id=?", (nia,)).fetchone())
        assert d.execute("SELECT status FROM club_requests WHERE id=?", (rid2,)).fetchone()[0] == "resolved"
        d.execute("UPDATE practices SET cancelled=1 WHERE id=?", (pid,)); d.commit()
    assert "Severe weather possible" not in coach.get("/practices/%d" % pid).get_data(as_text=True)


def test_short_details():
    long = "Flood Watch issued November 30 at 8:55PM PST until December 1 at 10:00PM PST by NWS San Diego CA"
    assert weather.short_detail("Flood Watch", long) == "until Dec 1, 10 PM"
    assert weather.short_detail("Wind Advisory", "Wind Advisory issued November 30 at 8:51PM PST until December 1 at 7:30PM PST by NWS") == "until Dec 1, 7:30 PM"
    assert weather.short_detail("Thunderstorms in the forecast", "Showers And Thunderstorms during practice") == "showers and thunderstorms during practice"
    assert weather.short_detail("Extreme heat in the forecast", "99°F during practice") == "99°F during practice"
    assert weather.until_text(dt.datetime(2026, 12, 2, 6, 0, tzinfo=UTC)) == "until Dec 1, 10 PM"
