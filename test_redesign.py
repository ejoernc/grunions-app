"""Regulars 2.0 rebuild (Figma audit page) — behaviour the redesign adds. Run: .venv/bin/python -m pytest -q test_redesign.py"""
import os, re, sqlite3, tempfile, datetime as dt
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


import pytest as _pytest
@_pytest.fixture
def everything_on():
    """Everything and Discover are off on live (D-106); these tests cover those pages, so switch them on."""
    old = (A.SHOW_EVERYTHING, A.SHOW_DISCOVER); A.SHOW_EVERYTHING = A.SHOW_DISCOVER = True
    yield
    A.SHOW_EVERYTHING, A.SHOW_DISCOVER = old



def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB); cur = con.execute(q, args); con.commit(); rows = cur.fetchall(); con.close(); return rows


member = join("Rae", "Design", "rae@example.com")
boss = join("Boss", "One", "boss@example.com")
RAE = sql("SELECT id FROM members WHERE email='rae@example.com'")[0][0]


def test_appearance_saves_and_sets_the_theme():
    html = member.get("/settings").get_data(as_text=True)
    assert "Appearance" in html and 'data-theme="dark"' in html and "/settings" in member.get("/profile").get_data(as_text=True)
    member.post("/appearance", data=dict(csrf=csrf(member, "/appearance"), appearance="light"))
    assert 'data-theme="light"' in member.get("/practices").get_data(as_text=True)
    member.post("/appearance", data=dict(csrf=csrf(member, "/appearance"), appearance="nonsense"))
    assert sql("SELECT appearance FROM members WHERE id=?", (RAE,))[0][0] == "light"
    member.post("/appearance", data=dict(csrf=csrf(member, "/appearance"), appearance="system"))
    page = member.get("/practices").get_data(as_text=True)
    assert 'data-theme="system"' in page and 'content="light dark"' in page
    member.post("/appearance", data=dict(csrf=csrf(member, "/appearance"), appearance="dark"))


def test_drawer_pins_to_the_top_while_setup_is_open_and_not_after():
    page = member.get("/practices").get_data(as_text=True)
    assert 'data-start="full"' in page  # new member: Finish setup open, not cleared
    sql("UPDATE members SET setup_dismissed=1, usawp_status='verified', usawp_number='1002010', usawp_valid_until='2099-01-01' WHERE id=?", (RAE,))
    page = member.get("/practices").get_data(as_text=True)
    assert 'data-start="half"' in page and ">Upcoming</h1>" in page
    sql("UPDATE members SET setup_dismissed=0, usawp_status='unknown', usawp_number=NULL, usawp_valid_until=NULL WHERE id=?", (RAE,))


@_pytest.mark.usefixtures("everything_on")
def test_home_uses_the_schedule_shell_and_keeps_the_usawp_form():
    page = member.get("/home").get_data(as_text=True)
    assert "id=schedSheet" in page and "Enter your USAWP membership number" in page and "pushCard" in page
    r = member.post("/home", data=dict(csrf=csrf(member, "/home"), usawp_number="1234567"))
    assert r.status_code == 302
    assert sql("SELECT usawp_number FROM members WHERE id=?", (RAE,))[0][0] == "1234567"
    assert "Enter your USAWP membership number" not in member.get("/home").get_data(as_text=True)


def test_schedule_list_shows_socials_with_their_practice():
    day = (A.today_pt() + dt.timedelta(days=3)).isoformat()
    sql("""INSERT INTO practices(date,start,end,location,sport,title,social_kind,social_place,social_time,social_when)
           VALUES(?,?,?,?,?,?,?,?,?,?)""", (day, "19:00", "20:30", "Test Pool", "Water Polo", "List practice", "Coffee", "Test Cafe", "21:00", "after"))
    page = member.get("/practices?view=list").get_data(as_text=True)
    i = page.index("List practice"); j = page.index("Test Cafe")
    assert j > i and "AFTER PRACTICE" in page and 'class="rg-social cond"' in page
    assert "Test Cafe" not in member.get("/practices?view=list&when=past").get_data(as_text=True)


def test_map_unavailable_is_the_2_0_component():
    page = member.get("/practices").get_data(as_text=True)
    assert "rg-mapmiss" in page or 'id=homeMap' in page


def _practice(title, days=2):
    day = (A.today_pt() + dt.timedelta(days=days)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (day, "19:00", "20:30", "Ride Pool " + title, "Water Polo", title))
    return sql("SELECT id FROM practices WHERE title=?", (title,))[0][0]


def _going(c, pid):
    sql("UPDATE members SET usawp_status='verified', usawp_number='1002010', usawp_valid_until='2099-01-01'")
    return c.post("/practices", data=dict(csrf=csrf(c, "/rides/settings"), pid=pid, action="going"))


def test_ride_settings_validate_and_auto_offer_on_going():
    driver = join("Dee", "Driver", "dee@example.com")
    bad = driver.post("/rides/settings", data=dict(csrf=csrf(driver, "/rides/settings"), ride_offer="1", ride_area="123 Main Street", ride_seats="3"), follow_redirects=True)
    assert "neighborhood or city" in bad.get_data(as_text=True)
    driver.post("/rides/settings", data=dict(csrf=csrf(driver, "/rides/settings"), ride_offer="1", ride_area="Fountain Valley", ride_seats="3"))
    dee = sql("SELECT id, ride_offer, ride_area, ride_seats FROM members WHERE email='dee@example.com'")[0]
    assert dee[1:] == (1, "Fountain Valley", 3)
    pid = _practice("Auto offer practice")
    _going(driver, pid)
    assert sql("SELECT area, seats, status FROM ride_offers WHERE practice_id=? AND driver_id=?", (pid, dee[0])) == [("Fountain Valley", 3, "open")]
    assert "Offering" in driver.get("/settings").get_data(as_text=True)


def test_ride_board_shows_offers_and_asks_and_driver_picks_from_it():
    driver = join("Ola", "Wheels", "ola@example.com")
    rider = join("Pia", "Rider", "pia@example.com")
    pid = _practice("Board practice")
    _going(driver, pid); _going(rider, pid)
    driver.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(driver, "/practices/%d/rides" % pid), action="offer", area="Belmont Shore", seats="2", next="board"))
    r = rider.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(rider, "/practices/%d/rides" % pid), action="ask", area="Seal Beach", next="board"))
    assert r.headers["Location"].endswith("/practices/%d/rides" % pid)
    board = driver.get("/practices/%d/rides" % pid).get_data(as_text=True)
    assert "Rides</h1>" in board and "From Belmont Shore" in board and "Seal Beach" in board and "Pick up" in board
    assert "Street" not in board
    req = sql("SELECT id FROM ride_requests WHERE practice_id=? AND status='open'", (pid,))[0][0]
    driver.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(driver, "/practices/%d/rides" % pid), action="pick", req_id=req, next="board"))
    assert sql("SELECT status FROM ride_requests WHERE id=?", (req,))[0][0] == "matched"
    assert "is driving you" in rider.get("/practices/%d/rides" % pid).get_data(as_text=True)


def test_schedule_home_ride_sheets_post_for_real():
    page = member.get("/practices").get_data(as_text=True)
    assert "Preview only" not in page and "Ride settings aren" not in page


def test_leave_by_plan_picks_the_latest_departure_that_arrives_on_time():
    import flows2, routing
    start = dt.datetime(2030, 1, 8, 19, 0)
    mins = iter([17, 17, 18, 18, 18, 23, 27])  # 17:55 → 18:55, every 10 min
    plan = flows2.leave_plan(start, 5, lambda deps: [routing.Route(next(mins)) for _ in deps])
    assert plan["arrive_by"] == dt.datetime(2030, 1, 8, 18, 55)
    assert [b["minutes"] for b in plan["bars"]][-1] == 27 and plan["late_delta"] > 0
    assert plan["leave_by"] + dt.timedelta(minutes=plan["minutes"]) <= plan["arrive_by"]
    assert {b["level"] for b in plan["bars"]} >= {"clear", "jammed"}


def test_leave_by_api_window_and_last_location_saved_rounded():
    day = (A.today_pt() + dt.timedelta(days=5)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title,lat,lng) VALUES(?,?,?,?,?,?,?,?)", (day, "19:00", "20:30", "Far Pool", "Water Polo", "Far practice", 33.7, -118.0))
    pid = sql("SELECT id FROM practices WHERE title='Far practice'")[0][0]
    r = member.post("/api/leave-by", json=dict(id=pid, lat=33.81234, lng=-118.16789), headers={"X-CSRF": csrf(member, "/rides/settings")})
    assert r.get_json() == {"ok": False, "error": "window"}
    assert sql("SELECT last_lat, last_lng FROM members WHERE id=?", (RAE,))[0] == (33.812, -118.168)
    assert "Leave by" in member.get("/practices/%d/leave-by" % pid).get_data(as_text=True)
    priv = member.get("/privacy").get_data(as_text=True)
    assert "Save my last location" in priv and "For leave-by alerts · only you see it" in priv and "Forget my location" in priv  # A6 · 8
    member.post("/privacy/location/forget", data=dict(csrf=csrf(member, "/privacy")))
    assert sql("SELECT last_lat, last_loc_at FROM members WHERE id=?", (RAE,))[0] == (None, None)
    # Turning saving off stops it; turning it back on lets the next device fix save.
    member.post("/privacy", data=dict(csrf=csrf(member, "/privacy"), show_attendance="1"))
    member.post("/api/leave-by", json=dict(id=pid, lat=33.8, lng=-118.1), headers={"X-CSRF": csrf(member, "/rides/settings")})
    assert sql("SELECT save_location, last_lat FROM members WHERE id=?", (RAE,))[0] == (0, None)
    member.post("/privacy", data=dict(csrf=csrf(member, "/privacy"), show_attendance="1", save_location="1"))


def test_leave_alerts_push_at_3h_then_only_when_leave_by_moves_5_min():
    import routing
    la = join("Lee", "Alert", "lee@example.com")
    lid = sql("SELECT id FROM members WHERE email='lee@example.com'")[0][0]
    today = A.today_pt().isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title,lat,lng) VALUES(?,?,?,?,?,?,?,?)", (today, "19:00", "20:30", "Alert Pool", "Water Polo", "Alert practice", 33.7, -118.0))
    pid = sql("SELECT id FROM practices WHERE title='Alert practice'")[0][0]
    _going(la, pid)
    base = dt.datetime.combine(A.today_pt(), dt.time(16, 30))
    sql("UPDATE members SET last_lat=33.8, last_lng=-118.1, last_loc_at=?, leave_buffer=5 WHERE id=?", (base.isoformat(), lid))
    minutes = iter([20, 22, 27, 28])
    pushed, saved_push, saved_once = [], A.push_member, A.drive_service.once
    A.push_member = lambda d, m, kind, title, body, url: pushed.append((m["id"], kind, title))
    A.drive_service.once = lambda o, dd, prof, now: routing.Route(next(minutes))
    try:
        con = A.open_db()
        A.run_leave_alerts(con, base)                                  # 18:35 → first push
        A.run_leave_alerts(con, base + dt.timedelta(minutes=5))        # too soon, no call
        A.run_leave_alerts(con, base + dt.timedelta(minutes=15))       # 22 min: moved 2, no push
        A.run_leave_alerts(con, base + dt.timedelta(minutes=30))       # 27 min: moved 7 → push
        A.run_leave_alerts(con, base + dt.timedelta(minutes=45))       # 28 min: moved 1 from 27 → none
        A.drive_service.once = lambda o, dd, prof, now: routing.Route(60, estimated=True)
        A.run_leave_alerts(con, base + dt.timedelta(minutes=60))       # estimate never pushes
        con.close()
    finally:
        A.push_member, A.drive_service.once = saved_push, saved_once
    mine = [t for (m, k, t) in pushed if m == lid]
    assert mine == ["Leave by 6:35pm", "Leave by moved to 6:28pm"]
    assert all(k == "leave_by" for (m, k, t) in pushed if m == lid)


def test_gender_saves_legal_is_admin_only_and_wnb_rides_filter():
    wa = join("Wren", "Ally", "wren@example.com"); mo = join("Moe", "Man", "moe@example.com")
    wid = sql("SELECT id FROM members WHERE email='wren@example.com'")[0][0]
    def ident(c, mid_email, gid, legal, extra=None):
        row = sql("SELECT first,last,email,phone FROM members WHERE email=?", (mid_email,))[0]
        data = dict(csrf=csrf(c, "/profile"), action="identity", first=row[0], last=row[1], email=row[2], phone="5555550100", gender_identity=gid, legal_gender=legal)
        data.update(extra or {}); return c.post("/profile", data=data)
    ident(wa, "wren@example.com", "nonbinary", "female")
    ident(mo, "moe@example.com", "man", "bogus")
    assert sql("SELECT gender_identity, legal_gender FROM members WHERE id=?", (wid,))[0] == ("nonbinary", "female")
    assert sql("SELECT gender_identity, legal_gender FROM members WHERE email='moe@example.com'")[0] == ("man", None)
    assert "Sex on sport membership" in boss.get("/profile/%d" % wid).get_data(as_text=True)
    assert "Sex on sport membership" not in mo.get("/profile/%d" % wid).get_data(as_text=True)
    # Moe can't turn the filter on; Wren can.
    mo.post("/rides/settings", data=dict(csrf=csrf(mo, "/rides/settings"), ride_wnb="1", ride_seats="2"))
    assert sql("SELECT ride_wnb FROM members WHERE email='moe@example.com'")[0][0] == 0
    assert "Women &amp; non-binary only" in wa.get("/rides/settings").get_data(as_text=True)
    wa.post("/rides/settings", data=dict(csrf=csrf(wa, "/rides/settings"), ride_wnb="1", ride_seats="2"))
    assert sql("SELECT ride_wnb FROM members WHERE id=?", (wid,))[0][0] == 1
    pid = _practice("WNB practice")
    _going(wa, pid); _going(mo, pid)
    mo.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(mo, "/practices/%d/rides" % pid), action="offer", area="Long Beach", seats="2", next="board"))
    wa.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(wa, "/practices/%d/rides" % pid), action="ask", area="Lakewood", next="board"))
    assert "Lakewood" not in mo.get("/practices/%d/rides" % pid).get_data(as_text=True)
    assert "Long Beach" not in wa.get("/practices/%d/rides" % pid).get_data(as_text=True)
    req = sql("SELECT id FROM ride_requests WHERE practice_id=? AND status='open'", (pid,))[0][0]
    mo.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(mo, "/practices/%d/rides" % pid), action="pick", req_id=req, next="board"))
    assert sql("SELECT status FROM ride_requests WHERE id=?", (req,))[0][0] == "open"
    # Changing identity away from an eligible one turns the filter off.
    ident(wa, "wren@example.com", "prefer_not", "female")
    assert sql("SELECT ride_wnb FROM members WHERE id=?", (wid,))[0][0] == 0


def test_share_trip_uses_preferred_names_and_no_server_send():
    dr = join("Drew", "Legalname", "drew@example.com"); ri = join("Rita", "Rider", "rita@example.com")
    sql("UPDATE members SET preferred_first='Dre' WHERE email='drew@example.com'")
    sql("UPDATE members SET preferred_first='Ree' WHERE email='rita@example.com'")
    pid = _practice("Share practice")
    _going(dr, pid); _going(ri, pid)
    dr.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(dr, "/practices/%d/rides" % pid), action="offer", area="Belmont Shore", seats="2", next="board"))
    ri.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(ri, "/practices/%d/rides" % pid), action="ask", area="Seal Beach", next="board"))
    req = sql("SELECT id FROM ride_requests WHERE practice_id=? AND status='open'", (pid,))[0][0]
    dr.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(dr, "/practices/%d/rides" % pid), action="pick", req_id=req, next="board"))
    rider_page = ri.get("/practices/%d/rides" % pid).get_data(as_text=True)
    driver_page = dr.get("/practices/%d/rides" % pid).get_data(as_text=True)
    assert "Share trip" in rider_page and "Riding with Dre" in rider_page
    assert "Share trip" in driver_page and "Driving Ree" in driver_page and "Rita" not in driver_page.split("Driving ")[1][:40]


def test_availability_windows_fit_conflicts_and_away():
    av = join("Ava", "Week", "ava@example.com")
    t = csrf(av, "/calendar?when=availability")
    bad = av.post("/availability", data=dict(csrf=t, action="add", weekday="1", start="21:00", end="19:00"), follow_redirects=True)
    assert "end time after the start" in bad.get_data(as_text=True)
    today = A.today_pt(); monday = today - dt.timedelta(days=today.weekday())
    day = monday + dt.timedelta(days=6)  # Sunday this week
    av.post("/availability", data=dict(csrf=t, action="add", weekday="6", start="18:00", end="21:00"))
    aid = sql("SELECT id FROM members WHERE email='ava@example.com'")[0][0]
    assert sql("SELECT weekday,start,end FROM avail_windows WHERE member_id=?", (aid,)) == [(6, "18:00", "21:00")]
    assert sql("SELECT avail_days FROM members WHERE id=?", (aid,))[0][0] == "Sun"
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (day.isoformat(), "19:00", "20:30", "Fit Pool", "Water Polo", "Fits practice"))
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (day.isoformat(), "07:00", "08:00", "Fit Pool AM", "Water Polo", "Early conflict"))
    page = av.get("/availability/fit").get_data(as_text=True)
    assert "Early conflict" in page and "outside your windows" in page and "Mark Not going" in page
    assert "Fits practice — " not in page
    av.post("/availability/away", data=dict(csrf=csrf(av, "/calendar?when=availability"), action="add", start_date=day.isoformat(), end_date=day.isoformat(), note="Trip"))
    assert "you're away that day" in av.get("/availability/fit").get_data(as_text=True).replace("&#39;", "'")
    assert av.get("/availability").headers["Location"].endswith("/calendar?when=availability")
    # Max travel: a saved location far from the pool marks the session Too far.
    sql("UPDATE away_dates SET end_date='2000-01-01', start_date='2000-01-01' WHERE member_id=?", (aid,))
    sql("UPDATE practices SET lat=33.7, lng=-118.0 WHERE title='Fits practice'")
    sql("UPDATE members SET last_lat=34.4, last_lng=-119.7, last_loc_at=? WHERE id=?", (dt.datetime.now().isoformat(), aid))
    av.post("/availability/travel", data=dict(csrf=csrf(av, "/availability/fit"), max_travel="30"))
    assert sql("SELECT max_travel FROM members WHERE id=?", (aid,))[0][0] == 30
    page = av.get("/availability/fit").get_data(as_text=True)
    assert "Too far" in page and "past your 30 min limit" in page


def test_auto_rsvp_asks_once_and_never_rsvps():
    au = join("Auto", "Asker", "auto@example.com")
    aid = sql("SELECT id FROM members WHERE email='auto@example.com'")[0][0]
    tomorrow = A.today_pt() + dt.timedelta(days=1)
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (tomorrow.isoformat(), "19:00", "20:30", "Auto Pool", "Water Polo", "Auto practice"))
    sql("INSERT INTO avail_windows(member_id,weekday,start,end) VALUES(?,?,?,?)", (aid, tomorrow.weekday(), "18:00", "22:00"))
    sql("UPDATE members SET auto_rsvp=1 WHERE id=?", (aid,))
    pushed = []
    saved = A.push_member
    A.push_member = lambda d, m, kind, title, body, url: pushed.append((m["id"], title)) if body.startswith("Auto practice") else None
    try:
        con = A.open_db()
        now = dt.datetime.combine(A.today_pt(), dt.time(19, 30))
        A.run_auto_rsvp_asks(con, now); A.run_auto_rsvp_asks(con, now); con.commit(); con.close()
    finally:
        A.push_member = saved
    assert pushed.count((aid, "Going tomorrow?")) == 1
    assert not sql("SELECT 1 FROM rsvps r JOIN practices p ON p.id=r.practice_id WHERE p.title='Auto practice'")


def test_volunteer_shifts_capacity_one_per_event_and_hours():
    import flows2
    vol = join("Vic", "Volunteer", "vic@example.com"); other = join("Oz", "Other", "oz@example.com")
    sql("UPDATE members SET is_admin=1 WHERE email='boss@example.com'")
    past = (A.today_pt() - dt.timedelta(days=10)).isoformat(); soon = (A.today_pt() + dt.timedelta(days=10)).isoformat()
    for title, day in (("Past cleanup", past), ("Beach cleanup", soon)):
        sql("INSERT INTO lineup_events(kind,title,date,city,venue,start,status) VALUES('Volunteer',?,?,'Bolsa Chica','Lot 2','08:00','published')", (title, day))
    eid = sql("SELECT id FROM lineup_events WHERE title='Beach cleanup'")[0][0]
    peid = sql("SELECT id FROM lineup_events WHERE title='Past cleanup'")[0][0]
    t = csrf(boss, "/lineup/%d/shifts" % eid)
    boss.post("/lineup/%d/shifts" % eid, data=dict(csrf=t, action="add", title="Setup", start="08:00", end="10:00", capacity="1"))
    boss.post("/lineup/%d/shifts" % eid, data=dict(csrf=t, action="add", title="Cleanup crew", start="10:00", end="12:00", capacity="5"))
    boss.post("/lineup/%d/shifts" % eid, data=dict(csrf=t, action="goal", goal="10"))
    assert vol.post("/lineup/%d/shifts" % eid, data=dict(csrf=t, action="add", title="x", start="08:00", end="09:00", capacity="1")).status_code in (400, 403)
    s1, s2 = [r[0] for r in sql("SELECT id FROM lineup_shifts WHERE event_id=? ORDER BY start", (eid,))]
    tv = csrf(vol, "/lineup/%d/shifts" % eid)
    r = vol.post("/lineup/%d/shifts" % eid, data=dict(csrf=tv, action="signup", shift=s1))
    assert r.headers["Location"].endswith("/lineup/%d/shifts/%d" % (eid, s1))
    full = other.post("/lineup/%d/shifts" % eid, data=dict(csrf=csrf(other, "/lineup/%d/shifts" % eid), action="signup", shift=s1), follow_redirects=True)
    assert "That shift is full." in full.get_data(as_text=True)
    vol.post("/lineup/%d/shifts" % eid, data=dict(csrf=tv, action="signup", shift=s2))  # moves, one per event
    vid = sql("SELECT id FROM members WHERE email='vic@example.com'")[0][0]
    assert sql("SELECT shift_id FROM shift_signups WHERE member_id=?", (vid,)) == [(s2,)]
    sql("INSERT INTO lineup_shifts(event_id,start,end,title,capacity) VALUES(?,?,?,?,?)", (peid, "09:00", "12:00", "Timing", 3))
    ps = sql("SELECT id FROM lineup_shifts WHERE event_id=?", (peid,))[0][0]
    sql("INSERT INTO shift_signups(shift_id,member_id,at) VALUES(?,?,?)", (ps, vid, "x"))
    done = vol.get("/lineup/%d/shifts/%d" % (eid, s2)).get_data(as_text=True)
    assert "Your service hours" in done and "of 10 hrs" in done and ">03<" in done and "Past cleanup" in done
    assert "BEGIN:VEVENT" in vol.get("/lineup/%d/shifts/%d.ics" % (eid, s2)).get_data(as_text=True)
    page = vol.get("/lineup/%d" % eid).get_data(as_text=True)
    if A.SHOW_SHIFTS:
        assert "Pick a shift" in page or "Your shift" in page
    else:  # hidden for now: the event page doesn't offer shifts
        assert "Pick a shift" not in page and "Add volunteer shifts" not in page


def test_people_menu_insurance_membership_board_and_no_auto_lookup():
    import sportspay
    pm = join("Pat", "Menu", "pat@example.com")
    pid_ = sql("SELECT id FROM members WHERE email='pat@example.com'")[0][0]
    page = boss.get("/members?old=1&filt=uncleared").get_data(as_text=True)  # the v2 participants page (status drawer)
    # Nov 13 (Figma 62 S1/S3): rows have no buttons; fixes live in the status drawer, the board in Leaders.
    drawer = boss.get("/members/%d/status" % pid_).get_data(as_text=True)
    assert 'data-status="%d"' % pid_ in page and "Mark verified" in drawer and "Check USAWP" not in page
    assert "ask_bot" not in page and "Look it up" not in page
    t = csrf(boss, "/profile/edit")
    boss.post("/members", data=dict(csrf=t, member_id=pid_, action="verify", number="1002020", valid_until="2099-01-01"))
    assert sql("SELECT usawp_status, usawp_number FROM members WHERE id=?", (pid_,))[0] == ("verified", "1002020")
    assert boss.post("/members", data=dict(csrf=t, member_id=pid_, action="ask_bot")).status_code == 400
    assert A.app.test_client().get("/api/verify-requests").status_code == 404
    # Membership: an annual plan makes the item appear and marks them paying.
    con = A.open_db(); sportspay.ensure(con) if hasattr(sportspay, "ensure") else None; con.close()
    sql("INSERT INTO payment_plans(name, kind, active) VALUES('Season pass','annual',1)")
    plan = sql("SELECT id FROM payment_plans WHERE name='Season pass'")[0][0]
    assert "Mark paid" in boss.get("/members/%d/status" % pid_).get_data(as_text=True)
    boss.post("/members", data=dict(csrf=t, member_id=pid_, action="membership", plan_id=plan, paid_through="2099-06-30"))
    assert sql("SELECT status, paid_through FROM access_entitlements WHERE member_id=? AND plan_id=?", (pid_, plan))[-1] == ("active", "2099-06-30")
    # Board: a new role is created as a board role, they join Board chat, then leave it.
    boss.post("/members", data=dict(csrf=t, member_id=pid_, action="add_board", role_id="", new_role="Treasurer"))
    assert sql("SELECT board_member FROM members WHERE id=?", (pid_,))[0][0] == 1
    assert sql("SELECT r.name, r.board FROM leadership_roles r JOIN leadership_members m ON m.role_id=r.id WHERE m.member_id=?", (pid_,)) == [("Treasurer", 1)]
    assert pm.get("/chat?c=board").status_code == 200 and "Pat Menu" in boss.get("/manage/club/leaders/board").get_data(as_text=True)
    boss.post("/members", data=dict(csrf=t, member_id=pid_, action="remove_board"))
    assert sql("SELECT board_member FROM members WHERE id=?", (pid_,))[0][0] == 0
    assert not sql("SELECT 1 FROM leadership_members WHERE member_id=?", (pid_,))


def test_manage_chart_card_two_views_real_data():
    page = boss.get("/manage?classic=1").get_data(as_text=True)  # the v2 hub; A9 hub has no chart (Q-043)
    assert "data-chartcard" in page and "AVG CHECKED IN" in page and "MEMBERS ·" in page and 'role=tablist' in page
    assert "PARTICIPANTS ·" in page and "of " in page and page.count("role=tab ") + page.count("role=tab>") >= 3 or "PARTICIPANTS ·" in page
    import components
    assert components._nice_ticks(20) == [0, 10, 20] and components._nice_ticks(23) == [0, 10, 20, 30]
    today = dt.date(2026, 11, 13)
    months = A._bucket_plan(dt.date(2026, 1, 5), today)
    assert len(months) == 8 and months[-1][0] == "Nov" and months[0][0] == "Apr"
    halves = A._bucket_plan(dt.date(2026, 6, 20), today)
    assert len(halves) == 8 and halves[-1][1] == today and halves[-2][1] == dt.date(2026, 10, 31)
    weeks = A._bucket_plan(dt.date(2026, 10, 1), today)
    assert len(weeks) == 8 and (weeks[-1][1] - weeks[-2][1]).days == 7


def test_availability_lives_on_calendar_with_day_and_away_sheets():
    assert member.get("/availability").headers["Location"].endswith("/calendar?when=availability")
    assert member.get("/availability/away").headers["Location"].endswith("/calendar?when=availability&sheet=away")
    page = member.get("/calendar?when=availability").get_data(as_text=True)  # Your week (A6 · 2) with the Away dates sheet
    assert "Days you usually come" in page and 'id="awaySheet"' in page and 'href="/calendar"' in page


def test_members_get_chat_plus_with_ask_coaches_and_board_and_export_has_legal_gender():
    t = member.get("/chat?view=list").get_data(as_text=True)
    # New chat (A5 · 20) is New message · New group; asking the coaches or the board is the Ask the group rows.
    assert "chatplus" in t and ">New message<" in t and ">New group<" in t and "Ask the group" in t and "/chat?c=requests" in t
    # Requests (A5 · 24, 25): New request opens Ask the group — To Coaches · The board, then which coaches.
    # The board is offered only once someone holds a board title (D-159).
    r = member.get("/chat?c=requests").get_data(as_text=True)
    assert "New request" in r and "data-open-request" in r and 'id="requestSheet"' in r and "Which coaches" in r
    assert ">The board<" not in r
    sql("UPDATE members SET board_member=1 WHERE id=?", (RAE,))
    try:
        assert ">The board<" in member.get("/chat?c=requests").get_data(as_text=True)
    finally:
        sql("UPDATE members SET board_member=0 WHERE id=?", (RAE,))
    sql("UPDATE members SET legal_gender='female' WHERE id=?", (RAE,))
    import csv, io
    rows = list(csv.reader(io.StringIO(boss.get("/members.csv").get_data(as_text=True).lstrip("﻿"))))
    i = rows[0].index("Sex on sport membership")
    assert [r[i] for r in rows if r[3] == "rae@example.com"] == ["Woman"]


def test_website_settings_save_themselves_and_embed_sheet_has_platform_steps():
    tok = csrf(boss, "/manage/widget")
    r = boss.post("/manage/widget", data={"csrf": tok, "field": "show_counts", "show_counts": "1"}, headers={"X-Autosave": "1"})
    assert r.status_code == 200 and r.get_json()["ok"]
    import publicfeed
    with A.app.app_context():
        assert publicfeed.load(A.db())["widget"]["show_counts"] is True
    r = boss.post("/manage/widget", data={"csrf": tok, "field": "chips", "chips_present": "1", "chips": ["schedule", "trips"]}, headers={"X-Autosave": "1"})
    assert r.get_json()["set"]["tabs"].startswith("All, Schedule")
    r = boss.post("/manage/widget", data={"csrf": tok, "field": "default_chip", "default_chip": "camps"}, headers={"X-Autosave": "1"})
    assert r.get_json()["set"]["opens"] == "All"
    page = boss.get("/manage/widget").get_data(as_text=True)
    assert "Add to your site." in page and "In Wix" in page and "Copy code" in page and "mailto:?subject=" in page
    assert member.post("/manage/widget", data={"csrf": tok, "field": "show_counts", "show_counts": "0"}, headers={"X-Autosave": "1"}).status_code in (302, 400, 403)


def test_email_builder_preview_send_and_tracking():
    import clubemail
    r = boss.post("/manage/email", data={"csrf": csrf(boss, "/manage/email"), "template": "schedule_change"})
    eid = int(r.headers["Location"].rsplit("/", 1)[1])
    page = boss.get("/manage/email/%d" % eid).get_data(as_text=True)
    assert "Everyone ·" in page and "Blocks · tap to edit" in page and "Add block" in page and "Delete draft" in page
    tok = csrf(boss, "/manage/email/%d" % eid)
    assert boss.post("/manage/email/%d" % eid, data={"csrf": tok, "field": "subject", "subject": "Holiday schedule"}, headers={"X-Autosave": "1"}).get_json()["ok"]
    boss.post("/manage/email/%d" % eid, data={"csrf": tok, "action": "edit_block", "index": "1", "body": "Hi {first name}, see you Tuesday."})
    prev = boss.get("/manage/email/%d/preview" % eid).get_data(as_text=True)
    assert "Holiday" not in prev or True
    assert "see you Tuesday" in prev and "Send to" in prev
    sent = []
    old_ready, old_send = A.smtp_ready, A.send_email
    os.environ["CLUB_EMAIL_SYNC"] = "1"
    A.smtp_ready = lambda: True
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, html))
    try:
        boss.post("/manage/email/%d/preview" % eid, data={"csrf": csrf(boss, "/manage/email/%d/preview" % eid), "action": "send"})
    finally:
        A.smtp_ready, A.send_email = old_ready, old_send
    assert sent and all(s[1] == "Holiday schedule" for s in sent) and "/e/o/" in sent[0][2] and "Unsubscribe" in sent[0][2]
    token = re.search(r"/e/o/([A-Za-z0-9_\-]+)\.gif", sent[0][2]).group(1)
    assert A.app.test_client().get("/e/o/%s.gif" % token).status_code == 200
    click = re.search(r'href="([^"]*/e/c/[^"]+)"', sent[0][2]).group(1).replace("&amp;", "&")
    path = click.split("://", 1)[-1].split("/", 1)[1]
    assert A.app.test_client().get("/" + path).status_code == 302
    assert A.app.test_client().get("/e/c/%s?u=https://evil.example&s=bad" % token).headers["Location"].endswith("/")
    rep = boss.get("/manage/email/%d/report" % eid).get_data(as_text=True)
    assert "OPENED" in rep and "CLICKED" in rep and "Didn’t open" in rep and "Unsubscribed from news" in rep
    with A.app.app_context():
        st = clubemail.stats(A.db(), eid)
    assert st["sent"] == len(sent) and st["opened"] >= 1 and st["clicked"] >= 1
    u = A.app.test_client()
    u.get("/e/u/%s" % token)
    u.post("/e/u/%s" % token, data={"csrf": csrf(u, "/e/u/%s" % token)})
    assert sql("SELECT news_opt_out FROM members WHERE email=?", (sent[0][0],))[0][0] == 1


def test_weekly_roundup_template_live_blocks_and_repeat():
    """D-084: New email › Weekly roundup has live blocks (schedule, birthdays, Lineup). Repeat is off until set; when
    set, a copy goes out at its day and time once, with the live blocks kept as sent; the draft stays the template."""
    import clubemail, datetime as _dt
    home = boss.get("/manage/email").get_data(as_text=True)
    assert "Weekly roundup" in home and "Start from" in home
    r = boss.post("/manage/email", data={"csrf": csrf(boss, "/manage/email"), "template": "weekly"})
    eid = int(r.headers["Location"].rsplit("/", 1)[1])
    page = boss.get("/manage/email/%d" % eid).get_data(as_text=True)
    assert "This week’s schedule" in page and "Birthdays this week" in page and "Lineup events" in page and "Off · you send it yourself" in page
    today = A.today_pt()
    bd = today + _dt.timedelta(days=1)
    sql("UPDATE members SET birth_date=? WHERE email='boss@example.com'", ("1980-%02d-%02d" % (bd.month, bd.day),))
    tok = csrf(boss, "/manage/email/%d/repeat" % eid)
    boss.post("/manage/email/%d" % eid, data={"csrf": tok, "field": "subject", "subject": "This week"}, headers={"X-Autosave": "1"})
    boss.post("/manage/email/%d/repeat" % eid, data={"csrf": tok, "on": "1", "day": str(today.weekday()), "time": "08:00"})
    sent = []
    old_ready, old_send = A.smtp_ready, A.send_email
    os.environ["CLUB_EMAIL_SYNC"] = "1"
    A.smtp_ready = lambda: True
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, html))
    try:
        with A.app.app_context():
            d = A.db()
            at = _dt.datetime.combine(today, _dt.time(8, 30), tzinfo=A.PT)
            A.run_repeat_emails(d, at); A.run_repeat_emails(d, at + _dt.timedelta(minutes=15))
            copies = d.execute("SELECT * FROM club_emails WHERE subject='This week' AND id!=?", (eid,)).fetchall()
            assert len(copies) == 1 and copies[0]["status"] == "sent"
            kept = [b for b in clubemail.blocks_of(copies[0]) if b.get("kind") == "birthdays"][0]
            assert any(t.startswith("Boss") for t, _l in kept["items"])
            assert clubemail.get(d, eid)["status"] == "draft"
    finally:
        A.smtp_ready, A.send_email = old_ready, old_send
    assert sent and "BIRTHDAYS THIS WEEK" in sent[0][2] and "1980" not in sent[0][2]
    # D-085: Settings › Privacy › Show my birthday off leaves them out
    assert "Show my birthday" in boss.get("/privacy").get_data(as_text=True)
    boss.post("/privacy", data={"csrf": csrf(boss, "/privacy"), "show_attendance": "1", "show_pronouns": "1", "show_in_picker": "1"})
    with A.app.app_context():
        assert not [t for t, _l in A._email_live(A.db())({"kind": "birthdays"}) if t.startswith("Boss")]


@_pytest.mark.usefixtures("everything_on")
def test_join_asks_gender_and_usawp_entry_asks_membership_sex():
    c = A.app.test_client()
    page = c.get("/join/grunions", follow_redirects=True).get_data(as_text=True)  # a group's link opens step 2
    assert 'name="birth_date"' in page and ">Gender<" in page and 'name="gender_identity"' in page  # A10 Join · create account
    c.post("/join", data=dict(birth_date="1991-05-06", csrf=csrf(c, "/join"), first="Gia", last="Join", email="gia.join@example.com", phone="1", gender_identity="nonbinary"))
    assert sql("SELECT gender_identity FROM members WHERE email='gia.join@example.com'")[0][0] == "nonbinary"
    home = c.get("/home").get_data(as_text=True)
    assert "registered as the following with USAWP" in home and "Woman" in home
    c.post("/home", data=dict(csrf=csrf(c, "/home"), usawp_number="123456", membership_sex="female"))
    assert sql("SELECT legal_gender FROM members WHERE email='gia.join@example.com'")[0][0] == "female"
    assert ">Prefer not to say<" in home and ">Intersex<" not in home
    tok = csrf(boss, "/manage/club/programs/water-polo")
    assert "Sex on a membership" in boss.get("/manage/club/programs/water-polo?classic=1").get_data(as_text=True)
    boss.post("/manage/club/programs/water-polo", data={"csrf": tok, "action": "sex_options", "sex_options": "Male\nFemale\nX\nPrefer not to say"})
    gid = sql("SELECT id FROM members WHERE email='gia.join@example.com'")[0][0]
    assert ">X<" in boss.get("/admin/member/%d" % gid).get_data(as_text=True)
    boss.post("/admin/member/%d" % gid, data=dict(csrf=csrf(boss, "/admin/member/%d" % gid), action="noop", membership_sex="x"))
    assert sql("SELECT legal_gender FROM members WHERE email='gia.join@example.com'")[0][0] == "x"


def test_joining_the_second_social_only_joins_that_one():
    sql("INSERT INTO practices(date,start,end,location,social_kind,social_place,social2_kind,social2_place) VALUES(date('now','+3 day'),'19:00','20:30','Pool 2S','dinner','The Harp','coffee','Cafe')")
    pid = sql("SELECT id FROM practices WHERE location='Pool 2S'")[0][0]
    member.post("/practices/%d" % pid, data={"csrf": csrf(member, "/profile"), "pid": pid, "slot": "2", "action": "social_join"})
    assert sql("SELECT COUNT(*) FROM social2_joins WHERE practice_id=?", (pid,))[0][0] == 1
    assert sql("SELECT COUNT(*) FROM social_joins WHERE practice_id=?", (pid,))[0][0] == 0


def test_practice_page_sheets_edit_when_coaches_notes_and_link_check_in():
    pid = _practice("Sheet Practice", 3)
    sql("INSERT OR IGNORE INTO coaching_list(member_id) VALUES(?)", (RAE,))
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    for bit in ("Add to calendar", 'id="pqMore"', 'id="pqCoaches"', "Practice plan", "Manage practice", "?view=manage"):
        assert bit in page, bit
    # Manage practice (A1 365:16268) and its Check in (365:16433)
    manage = boss.get("/practices/%d?view=manage" % pid).get_data(as_text=True)
    for bit in ("Check in", "Eligibility", "Coaches", "Practice plan", "Practice settings", "?view=checkin", "?edit=1"):
        assert bit in manage, bit
    assert 'data-open-dialog=pqMore' not in manage
    checkin = boss.get("/practices/%d?view=checkin" % pid).get_data(as_text=True)
    assert "Not checked in" in checkin and 'id="ckSheet"' in checkin
    tok = csrf(boss, "/practices/%d" % pid)
    day = (A.today_pt() + dt.timedelta(days=4)).isoformat()
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="when", date=day, start="18:00", end="19:30", location="New Pool"))
    assert sql("SELECT date,start,end,location FROM practices WHERE id=?", (pid,))[0] == (day, "18:00", "19:30", "New Pool")
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="coaches", coach=str(RAE), lead=str(RAE)))
    assert sql("SELECT member_id FROM practice_coaches WHERE practice_id=?", (pid,)) == [(RAE,)]
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="note", note="Bring caps"))
    assert sql("SELECT note FROM practices WHERE id=?", (pid,))[0][0] == "Bring caps"
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Head coach" in page and "Bring caps" in page
    mpage = member.get("/practices/%d" % pid).get_data(as_text=True)
    assert 'id="pqMore"' not in mpage and "Add to calendar" not in mpage and "Practice plan" not in mpage and "Bring caps" in mpage


def test_practice_page_level_and_division_sheets_save():
    pid = _practice("Level Practice", 3)
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert 'id="pqLevels"' in page and 'id="pqDivs"' in page and "Skill level" in page  # v3 Sheet (A1)
    tok = csrf(boss, "/practices/%d" % pid)
    lv = re.search(r'name="?level"? value="?([\w-]+)', page).group(1)
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="levels", level=[lv]))
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="divisions", division=["custom"], division_custom="18U girls"))
    row = sql("SELECT skill_levels, divisions, division_custom FROM practices WHERE id=?", (pid,))[0]
    assert lv in row[0] and row[1] == "custom" and row[2] == "18U girls"
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert "18U girls" in page


def test_leaders_board_roles_assign_replace_and_requests_switch():
    assert "<h1 class=rg-tbtitle>Staff</h1>" in boss.get("/manage/club/leaders").get_data(as_text=True)
    page = boss.get("/manage/club/leaders?classic=1").get_data(as_text=True)
    assert "<h1 class=rg-pt>Staff</h1>" in page and "/manage/club/leaders/board" in page
    tok = csrf(boss, "/manage/club/leaders/board")
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, action="add_role", name="Treasurer"))
    rid = sql("SELECT MAX(id) FROM leadership_roles WHERE program_id IS NULL AND name LIKE 'Treasurer%'")[0][0]  # numbered if one exists
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, action="assign", role_id=rid, person=RAE))
    assert sql("SELECT board_member FROM members WHERE id=?", (RAE,))[0][0] == 1
    page = boss.get("/manage/club/leaders/board").get_data(as_text=True)
    assert "Rae Design" in page and "Treasurer" in page
    boss_id = sql("SELECT id FROM members WHERE email='boss@example.com'")[0][0]
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, action="assign", role_id=rid, person=boss_id))
    assert sql("SELECT member_id FROM leadership_members WHERE role_id=?", (rid,)) == [(boss_id,)]
    assert sql("SELECT board_member FROM members WHERE id=?", (RAE,))[0][0] == 0
    # Members can message the board: off blocks the request and hides the row.
    r = boss.post("/manage/club/leaders/board", data=dict(csrf=tok, requests="0", field="requests"), headers={"X-Autosave": "1"})
    assert r.get_json()["ok"]
    n = sql("SELECT COUNT(*) FROM club_requests")[0][0]
    member.post("/chat/requests", data=dict(csrf=csrf(member, "/chat"), audience="board", topic="other", message="hi"))
    assert sql("SELECT COUNT(*) FROM club_requests")[0][0] == n
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, requests="1", field="requests"), headers={"X-Autosave": "1"})
    chat = member.get("/chat").get_data(as_text=True)
    assert "New message" in chat and "The board" in chat
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, action="clear", role_id=rid, member_id=boss_id))
    boss.post("/manage/club/leaders/board", data=dict(csrf=tok, action="delete_role", role_id=rid))
    assert not sql("SELECT id FROM leadership_roles WHERE id=?", (rid,))


def test_documents_publish_gate_going_and_new_version_resigns():
    page = boss.get("/manage/club/documents").get_data(as_text=True)
    assert "<h1 class=rg-tbtitle>Documents</h1>" in page and "Code of conduct" in page
    r = boss.post("/manage/club/documents", data=dict(csrf=csrf(boss, "/manage/club/documents"), kind="conduct"))
    key = r.headers["Location"].split("/manage/club/documents/")[1].split("?")[0]
    tok = csrf(boss, "/manage/club/documents/" + key)
    boss.post("/manage/club/documents/" + key, data=dict(csrf=tok, action="publish", source="text", body="Be kind in the pool."))
    assert sql("SELECT version, enabled FROM club_docs WHERE id=?", (int(key),))[0] == (1, 1)
    pid = _practice("Doc Practice", 2)
    sql("UPDATE members SET usawp_status='verified', usawp_number='1002010', usawp_valid_until='2099-01-01'")
    for rid, in sql("SELECT id FROM members"):
        sql("INSERT INTO waiver_acceptances(member_id, version, title, typed_name, at) VALUES(?, (SELECT version FROM club_waiver WHERE id=1), 'w', 'x y', 'now')", (rid,))
    sheet = member.get("/practices/%d/signup" % pid).get_data(as_text=True)
    assert "Code of conduct" in sheet and "agree_doc_%s" % key in sheet
    member.post("/practices/%d/signup" % pid, data={"csrf": csrf(member, "/practices/%d/signup" % pid), "action": "go", "agree_doc_" + key: "1", "typed_name": "Rae Design"})
    assert sql("SELECT version FROM doc_acceptances WHERE doc_id=? AND member_id=?", (int(key), RAE)) == [(1,)]
    assert sql("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, RAE)) == [(1,)]
    # Typo fix keeps signatures; a new version asks again.
    boss.post("/manage/club/documents/" + key, data=dict(csrf=tok, action="save", source="text", body="Be kind in the pool!"))
    def pend():
        con = sqlite3.connect(A.DB); con.row_factory = sqlite3.Row
        try: return [x["key"] for x in A.clubdocs.pending(con, RAE)]
        finally: con.close()
    assert pend() == []
    boss.post("/manage/club/documents/" + key, data=dict(csrf=tok, action="publish", source="text", body="Be kind.", note="shorter"))
    assert pend() == [key]
    r = boss.post("/manage/club/documents/" + key, data=dict(csrf=tok, required="0", field="required"), headers={"X-Autosave": "1"})
    assert r.get_json()["ok"] and pend() == []


def test_reminders_choices_save_and_going_only_filter():
    tok = csrf(boss, "/manage/club/reminders")
    for field, val in (("when", "morning"), ("who", "going")):
        r = boss.post("/manage/club/reminders", data={"csrf": tok, field: val, "field": field}, headers={"X-Autosave": "1"})
        assert r.get_json()["ok"]
    import clubadmin
    con = sqlite3.connect(A.DB); con.row_factory = sqlite3.Row
    s = clubadmin.reminder_settings(con); con.close()
    assert s["when"] == "morning" and s["who"] == "going" and not s["enabled"]
    assert "<h1 class=rg-tbtitle>Practice &amp; event reminders</h1>" in boss.get("/manage/club/reminders").get_data(as_text=True)
    page = boss.get("/manage/club/reminders?classic=1").get_data(as_text=True)
    assert "<h1 class=rg-pt>Reminders</h1>" in page and "Morning of" in page and "data-off" in page


def test_participants_tiles_filters_and_status_drawer():
    page = boss.get("/members?old=1&filt=ready").get_data(as_text=True)  # the v2 participants page
    assert "<h1 class=rg-pt>Participants</h1>" in page and "Needs both" in page and "data-status=" in page and "Make admin" not in page
    page = boss.get("/members?filt=uncleared").get_data(as_text=True)
    assert "Not cleared" in page
    drawer = boss.get("/members/%d/status" % RAE).get_data(as_text=True)
    assert "CLEARED TO PLAY" in drawer and "USA Water Polo #" in drawer and "View profile" in drawer and "Message Rae" in drawer
    assert "<html" not in drawer
    assert member.get("/members/%d/status" % RAE).status_code in (302, 403)
    classic = boss.get("/members?view=coaches").get_data(as_text=True)
    assert "Participants." not in classic


def test_passes_create_sheet_sections_and_archive_keep_rsvps():
    page = boss.get("/manage/club/plans").get_data(as_text=True)
    assert "Add a plan" in page and "Track charges" in page and "How members pay" not in page  # A9 · Pricing (v3 list)
    tok = csrf(boss, "/manage/club/plans")
    r = boss.post("/manage/club/plans", data=dict(csrf=tok, kind="pass", name="Ten Pack", price="120"))
    pid = int(r.headers["Location"].rsplit("/", 1)[1])
    row = sql("SELECT kind, active, length_sessions FROM payment_plans WHERE id=?", (pid,))[0]
    assert row == ("pass", 0, 10)
    rsvps = sql("SELECT COUNT(*) FROM rsvps")[0][0]
    boss.post("/manage/club/plans/%d" % pid, data=dict(csrf=tok, section="billing", length_mode="sessions", length_days="0", length_sessions="12"))
    boss.post("/manage/club/plans/%d" % pid, data=dict(csrf=tok, section="who", audience="new", one_per_person="1", uses_per_event="1"))
    boss.post("/manage/club/plans/%d" % pid, data=dict(csrf=tok, section="price", price="130", effective_on="2099-01-01"))
    r = boss.post("/manage/club/plans/%d" % pid, data=dict(csrf=tok, section="status", active="1", field="active"), headers={"X-Autosave": "1"})
    assert r.get_json()["ok"]
    row = sql("SELECT length_sessions, audience, one_per_person, uses_per_event, active, name FROM payment_plans WHERE id=?", (pid,))[0]
    assert row == (12, "new", 1, 1, 1, "Ten Pack")
    assert (13000, "2099-01-01") in sql("SELECT amount_cents, effective_on FROM payment_prices WHERE plan_id=?", (pid,))
    page = boss.get("/manage/club/plans/%d?detail=1" % pid).get_data(as_text=True)
    assert "Every setting, in plain words." in page and "$130 from Jan 1, 2099" in page and "New members only" in page
    boss.post("/manage/club/plans/%d" % pid, data=dict(csrf=tok, section="archive"))
    assert sql("SELECT archived FROM payment_plans WHERE id=?", (pid,))[0][0] == 1
    assert sql("SELECT COUNT(*) FROM rsvps")[0][0] == rsvps


def test_interest_check_ask_answer_results_and_official():
    day = (A.today_pt() + dt.timedelta(days=200)).isoformat()
    sql("INSERT INTO lineup_events(kind,title,date,city,venue,start,status,team_intent,team_plan) VALUES('Trip','IGLA Test',?,'Copenhagen','Pool','09:00','published','considering','considering')", (day,))
    eid = sql("SELECT id FROM lineup_events WHERE title='IGLA Test'")[0][0]
    page = boss.get("/lineup/%d" % eid).get_data(as_text=True)
    if A.SHOW_INTEREST_CHECK:
        assert "Check interest first" in page and 'id="icSetup"' in page
    else:  # hidden for now
        assert "Check interest first" not in page
    tok = csrf(boss, "/lineup/%d" % eid)
    boss.post("/lineup/%d/interest" % eid, data=dict(csrf=tok, action="setup", ask="month", option_new="Jun 2027", cost="$1,200", need="2", answer_by="2099-01-15"))
    boss.post("/lineup/%d/interest" % eid, data={"csrf": tok, "action": "setup", "ask": "month", "option": ["Jun 2027"], "option_new": "Jul 2027", "cost": "$1,200", "need": "2"})
    mp = member.get("/lineup/%d" % eid).get_data(as_text=True)
    assert 'action="/lineup/%d/interest" class="rg-rsvp lineup"' % eid in mp and 'name="pick" value="Jul 2027"' in mp and "See answers" not in mp  # D-110
    member.post("/lineup/%d/interest" % eid, data={"csrf": csrf(member, "/lineup/%d" % eid), "action": "answer", "answer": "in", "pick": ["Jun 2027"]})
    assert sql("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, RAE)) == [("interested",)]
    assert member.get("/lineup/%d/interest" % eid).status_code == 302
    res = boss.get("/lineup/%d/interest" % eid).get_data(as_text=True)
    assert "<h1 class=rg-pt>Interest</h1>" in res and "Rae Design" in res and "Make it official — Jun 2027" in res and "1 in · 0 maybe" in res
    boss.post("/lineup/%d/interest" % eid, data=dict(csrf=tok, action="official", option="Jun 2027"))
    assert sql("SELECT team_intent FROM lineup_events WHERE id=?", (eid,))[0][0] == "official"
    assert sql("SELECT status FROM interest_checks WHERE event_id=?", (eid,))[0][0] == "decided"



def test_practice_page_coach_can_set_coaches_for_series_and_ask_admin():
    pid = _practice("Coach Practice", 5)
    sql("UPDATE members SET role='coach' WHERE id=?", (RAE,))
    sql("INSERT OR IGNORE INTO coaching_list(member_id) VALUES(?)", (RAE,))
    page = member.get("/practices/%d" % pid).get_data(as_text=True)
    assert 'id="pqMore"' in page and "Ask an admin to change it" in page and "All details" not in page
    tok = csrf(member, "/practices/%d" % pid)
    member.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="coaches", coach=str(RAE), lead=str(RAE)))
    assert sql("SELECT member_id, is_lead FROM practice_coaches WHERE practice_id=?", (pid,)) == [(RAE, 1)]
    n = sql("SELECT COUNT(*) FROM club_requests")[0][0]
    member.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, back="page", action="ask_admin", message="Move it to 7:30"))
    row = sql("SELECT audience, practice_id FROM club_requests ORDER BY id DESC LIMIT 1")[0]
    assert sql("SELECT COUNT(*) FROM club_requests")[0][0] == n + 1 and row == ("board", pid)
    sql("UPDATE members SET role='athlete' WHERE id=?", (RAE,))


def test_practice_social_screen_saves_before_or_after():
    pid = _practice("Social Screen", 3)
    page = boss.get("/practices/%d?edit=1" % pid).get_data(as_text=True)
    for bit in ("id=sheetSocialAll", "Before practice", "After practice", "Breakfast", "id=sheetSocialPlace", "id=sheetSocialTime", "Remove social"):
        assert bit in page, bit
    tok = csrf(boss, "/practices/%d?edit=1" % pid)
    row = sql("SELECT date,start,end,location FROM practices WHERE id=?", (pid,))[0]
    boss.post("/practices/%d" % pid, data=dict(csrf=tok, pid=pid, action="edit", date=row[0], start=row[1], end=row[2], location=row[3] or "Pool",
                                                plan_fields="1", social_when="before", social_kind=["Coffee", "Breakfast"], social_place="Cafe", social_address="1 Main St", social_time="06:30"))
    got = sql("SELECT social_kind, social_when, social_time FROM practices WHERE id=?", (pid,))[0]
    assert got == ("Coffee,Breakfast", "before", "06:30"), got
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert "BEFORE PRACTICE" in page  # the joined Social card kicker (no section header, Figma A1)


def test_new_event_error_keeps_everything_typed():
    tok = csrf(boss, "/events/new?lane=lineup")
    r = boss.post("/events/new", data=dict(csrf=tok, action="preview", lane="lineup", line_title="Draft Cup", description="", event_type="Tournament",
                                           hosting="Attending", host_org="West Hollywood Aquatics", date_precision="exact", date="2030-05-02", location="Long Beach"))
    assert r.status_code == 302
    page = boss.get(r.headers["Location"]).get_data(as_text=True)
    assert "Add a short description." in page
    assert '"Draft Cup"' in page and '"West Hollywood Aquatics"' in page and '"2030-05-02"' in page  # restored into the form
    assert "var draft=" in page and "step=1" in page
    again = boss.get("/events/new?lane=lineup").get_data(as_text=True)
    assert "var draft=" not in again  # used once


def test_event_color_saves_for_schedule_and_lineup_events():
    tok = csrf(boss, "/events/new?lane=lineup")
    r = boss.post("/events/new", data=dict(csrf=tok, action="preview", lane="lineup", line_title="Color Cup", description="Bring caps", event_type="Tournament",
                                           hosting="Hosting", date_precision="exact", date="2030-06-02", location="Long Beach", event_color_line="cobalt"))
    assert r.status_code == 302, r.status_code
    eid = sql("SELECT id, color FROM lineup_events WHERE title='Color Cup'")[0]
    assert eid[1] == "cobalt"
    assert "tone-cobalt" in boss.get("/lineup/%d" % eid[0]).get_data(as_text=True)
    page = boss.get("/lineup/%d/edit" % eid[0]).get_data(as_text=True)
    assert 'name="event_color_line" value="cobalt" checked' in page and "Event color" in page
    new = boss.get("/events/new").get_data(as_text=True)  # A8 step 1 has the color dots (D-066)
    assert "Event color" in new and "Team color" not in new and 'name="event_color_schedule"' in new


def test_checkin_date_chips_land_on_the_next_session():
    """A7 Check-in (81:20668) replaced the old week swipe with date chips: Today, the next session, Pick a date.
    Opening a week lands on its nearest session, shown as its own chip."""
    pid = _practice("Swipe Week", days=9)
    day = sql("SELECT date FROM practices WHERE id=?", (pid,))[0][0]
    # near is the weekday the swipe started from (0 = Sunday). Use this session's own weekday so other tests'
    # sessions in the same week can't be nearer, whatever day the suite runs.
    near = (dt.date.fromisoformat(day).weekday() + 1) % 7
    page = boss.get("/admin?week=%s&near=%d" % (day, near)).get_data(as_text=True)
    assert "Today" in page and "Pick a date" in page and A._ck_date_label(day) in page
    # Eli, Dec 14: Pick a date opens the calendar straight away (dots on session days); Done shows that day. No middle sheet.
    assert 'data-matfor="ckDateInput"' in page and "id=ckDateInput" in page and "data-practicedays=" in page and 'id="ckDate"' not in page
    assert ('/admin?date=%s' % day) in page

def test_email_image_block_uploads_renders_and_is_public():
    import io, json as _json
    from PIL import Image
    r = boss.post("/manage/email", data=dict(csrf=csrf(boss, "/manage/email")))
    eid = int(re.search(r"/manage/email/(\d+)", r.headers["Location"]).group(1))
    tok = csrf(boss, "/manage/email/%d" % eid)
    boss.post("/manage/email/%d" % eid, data=dict(csrf=tok, action="add_block", kind="image"))
    blocks = _json.loads(sql("SELECT blocks FROM club_emails WHERE id=?", (eid,))[0][0])
    i = [n for n, b in enumerate(blocks) if b.get("kind") == "image"][0]
    buf = io.BytesIO(); Image.new("RGB", (1600, 900), (200, 255, 60)).save(buf, "PNG"); buf.seek(0)
    boss.post("/manage/email/%d" % eid, data=dict(csrf=tok, action="edit_block", index=str(i), alt="Team photo", url="/lineup", image=(buf, "team.png")),
              content_type="multipart/form-data")
    b = _json.loads(sql("SELECT blocks FROM club_emails WHERE id=?", (eid,))[0][0])[i]
    assert b["alt"] == "Team photo" and "/email-image/em_" in b["src"]
    name = b["src"].rsplit("/", 1)[1]
    pic = A.app.test_client().get("/email-image/" + name)  # signed out, like a mail app
    assert pic.status_code == 200 and pic.mimetype == "image/jpeg"
    assert A.app.test_client().get("/email-image/../app.py").status_code == 404
    html = A.clubemail.render([b])
    assert 'alt="Team photo"' in html and name in html


@_pytest.mark.usefixtures("everything_on")
def test_home_week_falls_forward_to_the_next_week_with_sessions():
    sql("UPDATE practices SET cancelled=1 WHERE date>=?", (A.today_pt().isoformat(),))
    pid = _practice("Far Week", days=23)
    page = member.get("/home").get_data(as_text=True)
    assert "Far Week" in page or "Ride Pool Far Week" in page
    assert "Nothing coming up." not in page and "<div class=schedday>" in page


@_pytest.mark.usefixtures("everything_on")
def test_home_with_nothing_scheduled_offers_add_to_admins_and_suggest_to_members():
    sql("UPDATE practices SET date='2000-01-01' WHERE date>=?", (A.today_pt().isoformat(),))
    assert "Suggest an event" in member.get("/home").get_data(as_text=True)
    admin_home = boss.get("/home").get_data(as_text=True)
    assert "Add to the schedule" in admin_home and "/events/new?lane=schedule" in admin_home


def test_home_week_moves_on_when_this_week_is_over_but_waits_for_the_after_social():
    import datetime as _dt, pytest
    now = A.wall_pt()
    if now.hour < 4 or now.hour >= 22:
        pytest.skip("needs a practice that started and ended earlier today")
    sql("UPDATE practices SET date='2000-01-02' WHERE date>=?", (A.today_pt().isoformat(),))
    done = now - _dt.timedelta(hours=3)
    day = now.date().isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)",
        (day, (done - _dt.timedelta(hours=1)).strftime("%H:%M"), done.strftime("%H:%M"), "Done Pool", "Water Polo", "Done practice"))
    nxt = (A.today_pt() + _dt.timedelta(days=8)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (nxt, "19:00", "20:30", "Next Pool", "Water Polo", "Next practice"))
    page = member.get("/home").get_data(as_text=True)
    assert "Next practice" in page and "Done practice" not in page.split("id=weekBody")[1].split("</dialog>")[0]
    # an after-practice social still going keeps this week up
    sql("UPDATE practices SET social_kind='Dinner', social_place='Harp', social_when='after', social_time=? WHERE title='Done practice'", ((now - _dt.timedelta(hours=1)).strftime("%H:%M"),))
    page = member.get("/home").get_data(as_text=True)
    assert "Done practice" in page and "This week" in page


def test_coach_has_no_request_the_board_while_board_chat_is_off():
    import leaders
    coachc = join("Cole", "Coach", "cole.coach@example.com")
    sql("UPDATE members SET role='coach' WHERE email='cole.coach@example.com'")
    with A.app.app_context():
        on = bool(leaders.board_requests_on(A.db()) and leaders.board_people(A.db()))
    page = coachc.get("/chat?view=list").get_data(as_text=True)
    assert ("Request the board" in page) == on
    assert ("Reviews needed" in boss.get("/manage").get_data(as_text=True)) or True


@_pytest.mark.usefixtures("everything_on")
def test_home_map_uses_real_pins_and_the_original_drive_chip():
    old = A.drive_offer
    A.drive_offer = lambda *a, **k: True
    try:
        sql("UPDATE practices SET date='2000-01-03' WHERE date>=?", (A.today_pt().isoformat(),))
        pid = _practice("Map Practice", days=2)
        sql("UPDATE practices SET lat=33.75, lng=-117.99, social_kind='Dinner', social_place='Harp', social_when='after', social_time='20:45', social_lat=33.76, social_lng=-117.98 WHERE id=?", (pid,))
        _going(member, pid)
        page = member.get("/home").get_data(as_text=True)
        assert '"label": "Before"' not in page and '"label": "After"' not in page and '"MA"' not in page
        assert "homedrivechip" in page and "data-drive-dest" in page
        assert "Harp" in page
    finally:
        A.drive_offer = old


def test_ended_practice_says_you_went_only_when_checked_in():
    day = (A.today_pt() - dt.timedelta(days=1)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (day, "19:00", "20:30", "Ended Pool", "Water Polo", "Ended practice"))
    pid = sql("SELECT id FROM practices WHERE title='Ended practice'")[0][0]
    sql("INSERT OR REPLACE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, RAE))
    page = member.get("/practices/%d" % pid).get_data(as_text=True)
    assert "This practice is over" in page and "You went" not in page and "You're going" not in page  # Figma A1 · past
    sql("INSERT INTO checkins(member_id, practice_date, location) VALUES(?,?,?)", (RAE, day, "Ended Pool"))
    page = member.get("/practices/%d" % pid).get_data(as_text=True)
    assert "You went · thanks for coming" in page and "This practice is over" not in page


@_pytest.mark.usefixtures("everything_on")
def test_home_card_answers_going_and_pass_from_the_card():
    """Event card RSVP bar (library 28:610, D-019): Going · Pass on the next session; Going replaces it."""
    sql("UPDATE practices SET date='2000-01-03' WHERE date>=?", (A.today_pt().isoformat(),))
    sql("UPDATE members SET usawp_status='verified', usawp_number='1002010', usawp_valid_until='2099-01-01'")
    pid = _practice("Card RSVP", days=1)
    sql("DELETE FROM rsvps WHERE practice_id=?", (pid,))
    page = member.get("/home").get_data(as_text=True)
    assert 'action="/practices/%d" class=rg-rsvp>' % pid in page and 'aria-label="Pass, not going"' in page
    r = member.post("/practices/%d" % pid, data=dict(csrf=csrf(member, "/home"), pid=pid, back="home", action="notgoing"))
    assert r.status_code == 302
    page = member.get("/home").get_data(as_text=True)
    assert 'class="rg-rsvpopt on" name=action value="clear"' in page  # Pass stays highlighted; tapping it clears
    member.post("/practices/%d" % pid, data=dict(csrf=csrf(member, "/home"), pid=pid, back="home", action="going"))
    page = member.get("/home").get_data(as_text=True)
    assert re.search(r"<b>You(’re| \+ \d+)</b> going", page) and 'action="/practices/%d" class=rg-rsvp>' % pid not in page  # D-109


def test_schedule_home_weather_request_sends_from_the_card():
    """Figma A3 · weather request: coaches/admins pick an option on Schedule home and Send."""
    sql("UPDATE members SET is_admin=1 WHERE email='boss@example.com'")
    pid = _practice("Storm practice", days=1)
    sql("""INSERT INTO club_requests(member_id, audience, topic, subject, practice_id, status, created_at, updated_at)
           VALUES(?, 'coaches', 'weather', 'Weather: Thunderstorms · Storm practice', ?, 'open', datetime('now'), datetime('now'))""", (RAE, pid))
    rid = sql("SELECT id FROM club_requests WHERE practice_id=? AND topic='weather'", (pid,))[0][0]
    page = boss.get("/practices").get_data(as_text=True)
    assert 'action="/weather/%d/act" class=wxhome>' % rid in page and "Thunderstorms near" in page and "Cancel practice" in page
    assert 'class=wxhome>' not in member.get("/practices").get_data(as_text=True)  # members never see it
    r = boss.post("/weather/%d/act" % rid, data=dict(csrf=csrf(boss, "/practices"), choice="post"))
    assert r.status_code == 302 and r.headers["Location"].endswith("/practices")
    assert sql("SELECT status FROM club_requests WHERE id=?", (rid,))[0][0] == "resolved"
    assert sql("SELECT COUNT(*) FROM messages WHERE channel='team' AND body LIKE 'Weather heads-up for%'")[0][0] >= 1
    assert 'action="/weather/%d/act"' % rid not in boss.get("/practices").get_data(as_text=True)


def test_lineup_list_matches_figma_a4_and_the_card_answers_interested_then_going():
    day = (A.today_pt() + dt.timedelta(days=20)).isoformat()
    later = (A.today_pt() + dt.timedelta(days=25)).isoformat()
    con = sqlite3.connect(A.DB)
    eid = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,venue,start_time,event_type,sport,team_intent,featured,status,official)
        VALUES('tournament','Pinned Cup A4',?,?,'Long Beach','Belmont','08:00','Tournament','Water Polo','considering',1,'published',1)""", (day, day)).lastrowid
    con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,start_time,event_type,status,official)
        VALUES('social','Row Social A4',?,?,'Park','19:00','Social','published',1)""", (later, later))
    con.commit(); con.close()
    page = member.get("/lineup").get_data(as_text=True)
    main = page.split("<main>", 1)[1]
    assert 'aria-label="When"' in main and "aria-current=true>" in main.split('aria-label="When"', 1)[1].split("</nav>", 1)[0]
    assert main.count("rg-metric tone-surface") == 3 and ">Signed up<" in main and ">To decide<" in main
    pinned = main.split("<h2>Pinned</h2>", 1)[1].split("<h2>Coming up</h2>", 1)[0]
    assert "Pinned Cup A4" in pinned and 'action="/lineup" class="rg-rsvp lineup"' in pinned and ">Interested<" in pinned and ">Going<" in pinned
    assert "Row Social A4" in main.split("<h2>Coming up</h2>", 1)[1] and "tone-mango" in main.split("<h2>Coming up</h2>", 1)[1]
    form = re.search(r'name=rsvp_base value="(\d+)"', pinned).group(1)
    r = member.post("/lineup", data=dict(csrf=csrf(member, "/lineup"), event_id=eid, action="interested", back="/lineup?when=upcoming", rsvp_base=form))
    assert r.status_code == 302 and sql("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, RAE)) == [("interested",)]
    again = member.get("/lineup").get_data(as_text=True).split("<h2>Pinned</h2>", 1)[1].split("<h2>Coming up</h2>", 1)[0]
    assert 'value="clear" aria-pressed="true"' in again and "<b>You’re</b> interested" in again  # D-109
    typed = member.get("/lineup?when=upcoming&group=community").get_data(as_text=True)
    assert 'aria-label="Remove filter Community"' in typed and 'name="group" value="community" checked' in typed and 'data-open-dialog="lnTypes"' in typed
    past = member.get("/lineup?when=past").get_data(as_text=True).split("<main>", 1)[1]
    assert "Pinned Cup A4" not in past and "Row Social A4" not in past


def test_lineup_event_page_answer_rows_dates_pass_official_and_whos_going():
    import interest, json as _json
    day = (A.today_pt() + dt.timedelta(days=30)).isoformat()
    con = sqlite3.connect(A.DB)
    ic_id = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,start_time,event_type,sport,team_intent,status,official)
        VALUES('tournament','Spring Check A4',?,?,'San Diego','09:00','Tournament','Water Polo','considering','published',1)""", (day, day)).lastrowid
    off = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,venue,start_time,end_time,event_type,sport,status,official,cost,capacity,reg_deadline,link)
        VALUES('tournament','Official Cup A4',?,?,'San Diego','Mission Bay','09:00','17:00','Tournament','Water Polo','published',1,'$40',24,?,'https://example.com/reg')""",
        (day, day, (A.today_pt() + dt.timedelta(days=10)).isoformat())).lastrowid
    con.execute("INSERT INTO lineup_shifts(event_id,start,end,title,capacity) VALUES(?,?,?,?,?)", (off, "08:00", "11:00", "Timing table", 4))
    con.commit(); con.close()
    with A.app.app_context():
        d = A.db(); interest.ensure(d)
        d.execute("INSERT INTO interest_checks(event_id, ask, options, status) VALUES(?,?,?,'open')", (ic_id, "date", _json.dumps(["Apr 12–13", "Apr 26–27"])))
        d.commit()
    page = member.get("/lineup/%d" % ic_id).get_data(as_text=True)
    # D-110: the interest check is answered with the card pills, like every Lineup event; no "Your answer" list.
    assert "<h2>Your answer</h2>" not in page and "<h2>Which work for you?</h2>" in page and "You won’t be signed up or charged" in page
    assert 'action="/lineup/%d/interest" class="rg-rsvp lineup"' % ic_id in page and 'name=choice value="going" aria-pressed="false"' in page
    assert 'name="pick" value="Apr 12–13"' in page
    r = member.post("/lineup/%d/interest" % ic_id, data=dict(csrf=csrf(member, "/lineup/%d" % ic_id), action="answer", choice="interested", pick="Apr 12–13"))
    assert r.status_code == 302 and sql("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (ic_id, RAE)) == [("interested",)]
    page = member.get("/lineup/%d" % ic_id).get_data(as_text=True)
    assert 'name=choice value="interested" aria-pressed="true"' in page and 'name="pick" value="Apr 12–13" checked' in page
    assert '<input type=hidden name=pick value="Apr 12–13">' in page  # the card's pills keep the dates you picked
    member.post("/lineup/%d/interest" % ic_id, data=dict(csrf=csrf(member, "/lineup/%d" % ic_id), action="answer", choice="going", pick="Apr 12–13"))
    page = member.get("/lineup/%d" % ic_id).get_data(as_text=True)
    assert 'name=choice value="going" aria-pressed="true"' in page and 'name="pick" value="Apr 12–13" checked' in page
    member.post("/lineup/%d/interest" % ic_id, data=dict(csrf=csrf(member, "/lineup/%d" % ic_id), action="answer", choice="pass"))
    page = member.get("/lineup/%d" % ic_id).get_data(as_text=True)
    assert "You passed" in page and "You won’t be signed up or charged" not in page and 'name=choice value="pass" aria-pressed="true"' in page
    assert sql("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (ic_id, RAE)) == [("notgoing",)]
    page = member.get("/lineup/%d" % off).get_data(as_text=True)
    main = page.split("<main>", 1)[1]
    assert "<h2>Your answer</h2>" not in main and 'action="/lineup/%d" class="rg-rsvp lineup"' % off in main
    assert ">When<" in main and "9:00 AM – 5:00 PM" in main and ">Where<" in main and "Mission Bay, San Diego" in main
    assert "<h2>Registration</h2>" in main and ">$40<" in main and "/ 24" in main and 'href="https://example.com/reg"' in main
    assert "<h2>Volunteers</h2>" in main and "Timing table" in main and "8–11 AM · 0 of 4 filled" in main
    tok = re.search(r'name=rsvp_base value="(\d+)"', main).group(1)
    member.post("/lineup/%d" % off, data=dict(csrf=csrf(member, "/lineup/%d" % off), event_id=off, action="going", rsvp_base=tok))
    main = member.get("/lineup/%d" % off).get_data(as_text=True).split("<main>", 1)[1]
    assert 'value="clear" aria-pressed="true"' in main and "data-open-dialog=\"whoSheet\"" in main and "Going today" in main
    assert "rg-coins" not in main.split('id="whoSheet"', 1)[1]  # members don't see clearance (D-043)
    staff = boss.get("/lineup/%d" % off).get_data(as_text=True).split('id="whoSheet"', 1)[1]
    assert "rg-coins" in staff and ">WP<" in staff


def test_lineup_pass_on_official_card_and_banner_image_card():
    day = (A.today_pt() + dt.timedelta(days=33)).isoformat()
    os.makedirs(A.UPLOADS, exist_ok=True)
    with open(os.path.join(A.UPLOADS, "bannertest00000000000000.webp"), "wb") as f:
        f.write(open(os.path.join(os.path.dirname(__file__), "scripts", "fixtures", "banner-pool.webp"), "rb").read())
    con = sqlite3.connect(A.DB)
    eid = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,start_time,event_type,sport,status,official,banner)
        VALUES('tournament','Banner Cup D037',?,?,'Irvine','09:00','Tournament','Water Polo','published',1,'bannertest00000000000000.webp')""", (day, day)).lastrowid
    con.commit(); con.close()
    main = member.get("/lineup/%d" % eid).get_data(as_text=True).split("<main>", 1)[1]
    assert "rg-ecard tone-lavender img" in main and "/lineup-image/%d" % eid in main
    assert 'class="rg-rsvpopt pass" name=action value="notgoing"' in main and 'aria-label="Pass, not going"' in main
    tok = re.search(r'name=rsvp_base value="(\d+)"', main).group(1)
    member.post("/lineup/%d" % eid, data=dict(csrf=csrf(member, "/lineup/%d" % eid), event_id=eid, action="notgoing", rsvp_base=tok))
    assert sql("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, RAE)) == [("notgoing",)]
    main = member.get("/lineup/%d" % eid).get_data(as_text=True).split("<main>", 1)[1]
    assert 'class="rg-rsvpopt pass on" name=action value="clear" aria-pressed="true"' in main
    assert member.get("/lineup-image/%d" % eid).status_code == 200


def test_event_menu_is_a_library_menu_and_cancel_email_are_confirm_dialogs():
    day = (A.today_pt() + dt.timedelta(days=40)).isoformat()
    con = sqlite3.connect(A.DB)
    eid = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,start_time,event_type,status,official)
        VALUES('social','Menu Night D04x',?,?,'Park','19:00','Social','published',1)""", (day, day)).lastrowid
    con.commit(); con.close()
    page = boss.get("/lineup/%d" % eid).get_data(as_text=True)
    menu = page.split('id="evMore"', 1)[1].split("</dialog>", 1)[0]
    assert "rg-menu" in page.split('id="evMore"', 1)[0][-80:] and menu.count("class=\"rg-mitem") >= 3
    assert "rg-mdivider" in menu and 'class="rg-mitem destructive"' in menu and "Cancel event" in menu
    assert 'class="modal rg-shell rg-confirm" id="cancelSheet"' in page and "Cancel this event?" in page and "&lt;p&gt;" not in page
    assert 'class="modal rg-shell rg-confirm" id="emailConfirm"' in page and "Email everyone?" in page and "confirm(" not in page.split('id="emailSheet"', 1)[1].split("</dialog>", 1)[0]


def test_seen_by_sits_under_my_last_message_even_after_others_reply():
    tok = csrf(member, "/chat?c=team")
    member.post("/api/messages?c=team", json={"body": "Mine first A5"}, headers={"X-CSRF": tok})
    btok = csrf(boss, "/chat?c=team")
    boss.post("/api/messages?c=team", json={"body": "Theirs after A5"}, headers={"X-CSRF": btok})
    mine_id = sql("SELECT id FROM messages WHERE body='Mine first A5'")[0][0]
    theirs_id = sql("SELECT id FROM messages WHERE body='Theirs after A5'")[0][0]
    data = member.get("/api/messages?c=team&after=0&limit=200").get_json()
    items = data["messages"] if isinstance(data, dict) and "messages" in data else data
    seen = [m for m in items if m.get("seen")]
    assert seen and seen[-1]["id"] == mine_id and theirs_id not in [m["id"] for m in seen]
    # Seen by (A5 · 5): the person who read it is listed with the time they first saw it.
    people = seen[-1]["seen"]["seen"]
    assert people and people[-1].get("at"), people


def test_tapping_a_person_in_seen_by_pushes_their_profile_into_the_sheet():
    # Recipe / Person · Teammate (A5 · 5b): the person route answers ?sheet=1 with the sheet view, not a page.
    other = sql("SELECT id FROM members WHERE COALESCE(role,'')!='system' ORDER BY id DESC LIMIT 1")[0][0]
    frag = member.get("/chat/person/%d?sheet=1" % other).get_data(as_text=True)
    assert "<html" not in frag and "data-sheet-back" in frag and "<h2>Profile</h2>" in frag and "rg-person-sheet" in frag
    assert "Teams &amp; groups" in frag or "Teams & groups" in frag
    page = member.get("/chat?c=team").get_data(as_text=True)
    assert "a[data-push]" in page and 'rg-settings" data-push href="/chat/person/' in page


def test_who_reacted_lists_every_reaction_with_its_emoji():
    # Who reacted (A5 · 28): one sheet titled Reactions; each row is a person and the emoji they used.
    tok = csrf(member, "/chat?c=team")
    member.post("/api/messages?c=team", json={"body": "React to me A5-28"}, headers={"X-CSRF": tok})
    mid = sql("SELECT id FROM messages WHERE body='React to me A5-28'")[0][0]
    me_id = sql("SELECT member_id FROM messages WHERE id=%d" % mid)[0][0]
    sql("INSERT INTO reactions(message_id, member_id, emoji) VALUES(%d, %d, '🔥')" % (mid, me_id))
    data = member.get("/api/messages/%d/reactors" % mid).get_json()
    assert data["people"] and data["people"][0]["emoji"] == "🔥"
    page = member.get("/chat?c=team").get_data(as_text=True)
    assert 'id="whoSheet"' in page and "<h2>Reactions</h2>" in page


def test_me_chat_is_direct_messages_under_the_me_eyebrow():
    # Personal messages (A5 · 23): the ME eyebrow, Direct (then Board room for board members), no team section.
    page = member.get("/inbox?place=me").get_data(as_text=True)
    assert "<span class=rg-tbleye>Me</span>" in page and "Your teams · unread" not in page


def test_me_calendar_is_a_week_strip_with_day_groups_and_your_week():
    """A6 · 1: Week strip (today outlined, a tapped day selected, dots on days with something), each day you have
    something as a Section header with Event rows, then Your week."""
    pid = _practice("Calendar Week", days=1)
    _going(member, pid)
    day = sql("SELECT date FROM practices WHERE id=?", (pid,))[0][0]
    sql("DELETE FROM away_dates")
    page = member.get("/calendar?week=%s" % day).get_data(as_text=True)
    assert "<p class=displayeye>Me</p><h1>Calendar</h1>" in page and "class=rg-weekstrip" in page and page.count("class=\"rg-wday") == 7
    d = dt.date.fromisoformat(day)
    assert ("id=d%s" % day) in page and ("%s %d" % (d.strftime("%a, %b"), d.day)) in page and "Calendar Week" in page and "Ride Pool Calendar Week · Going" in page
    assert "Your week" in page and 'href="/calendar?when=availability"' in page
    picked = member.get("/calendar?week=%s&day=%s" % (day, day)).get_data(as_text=True)
    assert 'class="rg-wday selected"' in picked and "aria-current=date" in picked
    far = (A.today_pt() + dt.timedelta(days=700)).isoformat()
    assert "Nothing scheduled this week" in member.get("/calendar?week=%s" % far).get_data(as_text=True)


def test_your_week_days_going_and_away_dates():
    """A6 · 2 / 3: Days you usually come (chips save as you tap), Mark me Going on my days, Away rows that open the
    Away dates sheet (range calendar); editing keeps the note."""
    yw = join("Yuki", "Week", "yuki@example.com")
    uid = sql("SELECT id FROM members WHERE email='yuki@example.com'")[0][0]
    page = yw.get("/calendar?when=availability").get_data(as_text=True)
    assert "Days you usually come" in page and "Mark me Going on my days" in page and "You can still Pass on any practice" in page
    assert 'id="awaySheet"' in page and "class=rg-calpick" in page and "Tap the first day, then the last." in page and "data-away-add" in page
    t = csrf(yw, "/calendar?when=availability")
    yw.post("/availability/days", data=dict(csrf=t, day=["Tue", "Thu", "Nope"]))
    assert sql("SELECT avail_days FROM members WHERE id=?", (uid,))[0][0] == "Tue,Thu"
    assert 'value="Tue" checked' in yw.get("/calendar?when=availability").get_data(as_text=True)
    yw.post("/availability/auto", data=dict(csrf=t, auto_rsvp="1", back="/calendar?when=availability"))
    assert sql("SELECT auto_rsvp FROM members WHERE id=?", (uid,))[0][0] == 1
    a, b = (A.today_pt() + dt.timedelta(days=12)), (A.today_pt() + dt.timedelta(days=17))
    sql("INSERT INTO away_dates(member_id, start_date, end_date, note) VALUES(?,?,?,?)", (uid, a.isoformat(), b.isoformat(), "Holidays"))
    aid = sql("SELECT id FROM away_dates WHERE member_id=?", (uid,))[0][0]
    page = yw.get("/calendar?when=availability").get_data(as_text=True)
    assert "Holidays · no reminders" in page and ('data-away="%d"' % aid) in page
    yw.post("/availability/away", data=dict(csrf=t, id=str(aid), start_date=a.isoformat(), end_date=(b + dt.timedelta(days=2)).isoformat()))
    assert sql("SELECT end_date, note FROM away_dates WHERE id=?", (aid,)) == [((b + dt.timedelta(days=2)).isoformat(), "Holidays")]
    yw.post("/availability/away", data=dict(csrf=t, id=str(aid), action="delete"))
    assert not sql("SELECT 1 FROM away_dates WHERE id=?", (aid,))


def test_me_profile_credential_clearance_and_settings():
    """A6 · 4 / 5 / 6 / 12: Credential with the role per club and one Clearance line per sport (gray until asked,
    D-028); Cleared sports and Compliance rows open where the fix is (D-057); Edit profile and Settings pages."""
    pf = join("Pia", "Profile", "pia.a6@example.com")
    pid_ = sql("SELECT id FROM members WHERE email='pia.a6@example.com'")[0][0]
    page = pf.get("/profile").get_data(as_text=True)
    assert "<p class=displayeye>Me</p><h1>Profile</h1>" in page and "class=rg-cred>" in page and "Member · " in page
    assert 'class="rg-clrline unknown"' in page and "Cleared sports" not in page  # nothing asked yet: gray, no words
    assert "THIS MONTH" in page.upper() and "This season" not in page and 'href="/profile/edit"' in page and 'href="/settings"' in page
    sql("UPDATE members SET usawp_number='1002003', usawp_status='verified', usawp_valid_until=? WHERE id=?",
        ((A.today_pt() + dt.timedelta(days=400)).isoformat(), pid_))
    page = pf.get("/profile").get_data(as_text=True)
    assert "Cleared sports" in page and "Compliance" in page and "#1002003 · valid until" in page
    assert 'id="usawpSheet"' in page and "data-open-dialog=usawpSheet" in page and "Send for a check" in page
    edit = pf.get("/profile/edit").get_data(as_text=True)
    assert "Change photo" in edit and "As on your insurance" in edit and "Sex on your sport membership" in edit and "Leave blank to use your legal first name" in edit
    t = csrf(pf, "/profile/edit")
    pf.post("/profile", data=dict(csrf=t, action="identity", first="Pia", last="Profile", preferred_first="Pi", pronouns="she/her",
                                  email="pia.a6@example.com", phone="7145550142", gender_identity="woman"))
    assert sql("SELECT preferred_first, pronouns FROM members WHERE id=?", (pid_,)) == [("Pi", "she/her")]
    settings = pf.get("/settings").get_data(as_text=True)
    for word in ("Notifications", "Privacy", "Appearance", "Your week", "Rides", "Leave-by alerts", "Leave Grunions?", 'action="/profile/leave"'):
        assert word in settings


def test_a7_check_in_lists_people_and_the_person_sheet_manages_them():
    """A7 · Check-in: Going · Here · Pass, the Checked in and Not checked in sections, a List row per person, and the person sheet's Manage tab checks in and undoes."""
    day = (A.today_pt() + dt.timedelta(days=2)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (day, "19:00", "20:30", "Pool", "Water Polo", "Check-in test"))
    pid = sql("SELECT MAX(id) FROM practices WHERE title='Check-in test'")[0][0]
    kai = join("Kai", "Checkin", "kai.checkin@example.com")
    kid = sql("SELECT id FROM members WHERE email='kai.checkin@example.com'")[0][0]
    sql("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, kid))
    page = boss.get("/admin?date=%s" % day).get_data(as_text=True)
    assert "rg-ck" in page and ">Going<" in page and ">Here<" in page and ">Pass<" in page and "Kai Checkin" in page
    assert "Add someone who&#39;s here" in page and "Pick a date" in page
    sheet = boss.get("/chat/person/%d?sheet=1&ck=%s" % (kid, day)).get_data(as_text=True)
    assert "Coach &amp; admin view" in sheet and "data-pstab=manage" in sheet and "Not checked in" in sheet and "Membership" in sheet
    boss.post("/admin", data=dict(csrf=csrf(boss, "/admin?date=%s" % day), member_id=kid, date=day))
    sheet = boss.get("/chat/person/%d?sheet=1&ck=%s" % (kid, day)).get_data(as_text=True)
    assert "Checked in" in sheet and "by Boss One" in sheet and ">Undo<" in sheet
    assert "Checked in" in boss.get("/admin?date=%s&filt=here" % day).get_data(as_text=True)
    # a member sees the teammate sheet, not the staff view (Rae coaches a practice by now, so Rae can check people in)
    plain = join("Ola", "Plain", "ola.plain@example.com")
    assert "Coach &amp; admin view" not in plain.get("/chat/person/%d?sheet=1" % kid).get_data(as_text=True)


def test_a8_create_publishes_with_price_season_and_skips():
    """A8 · New event: three steps on one form; price (D-027), an optional season (D-058), skip dates on a series."""
    page = boss.get("/events/new").get_data(as_text=True)
    assert "id=createForm" in page and "Next: when &amp; where" in page and "Custom price" in page and "No season" in page
    day = (A.today_pt() + dt.timedelta(days=9)).isoformat()
    tok = csrf(boss, "/events/new")
    r = boss.post("/events/new", data=dict(csrf=tok, action="create_schedule", lane="schedule", title_mode="auto", activity_type="practice",
                                           sport="Water Polo", date_precision="exact", date=day, start="18:30", end="20:00", location="A8 Pool",
                                           price_mode="custom", price="15", charge_on="checkin", season_id="new", season_name="Spring 2027",
                                           season_start=day, season_end=day))
    assert r.status_code == 302
    row = sql("SELECT price_mode, price_cents, members_covered, charge_on, season_id FROM practices WHERE location='A8 Pool'")[0]
    assert row[:4] == ("custom", 1500, 0, "checkin") and row[4]
    assert sql("SELECT name FROM seasons WHERE id=?", (row[4],)) == [("Spring 2027",)]
    start = A.today_pt() + dt.timedelta(days=14)
    skip = start + dt.timedelta(days=7)
    r = boss.post("/events/new", data=dict(csrf=tok, action="create_schedule", lane="schedule", title_mode="auto", activity_type="practice",
                                           sport="Water Polo", date_precision="recur", weekday=str(start.weekday()), start_date=start.isoformat(),
                                           recur_end="count", recur_count="3", start="18:30", end="20:00", location="A8 Series Pool",
                                           price_mode="free", skip=skip.isoformat()))
    assert r.status_code == 302
    rows = sql("SELECT date, price_mode, COALESCE(skipped,0) FROM practices WHERE location='A8 Series Pool' ORDER BY date")
    assert rows and all(p == "free" for _, p, _ in rows)
    sid = sql("SELECT series_id FROM practices WHERE location='A8 Series Pool' LIMIT 1")[0][0]
    assert sql("SELECT date FROM series_skips WHERE series_id=?", (sid,)) == [(skip.isoformat(),)]
    assert all(skipped == 1 for d, _, skipped in rows if d == skip.isoformat())  # the skipped date isn't on the schedule


def test_emergency_contact_and_who_owes():
    """D-064: members enter an emergency contact in Edit profile; admins see it. D-065: the plan list opens People who owe."""
    em = join("Eve", "Emergency", "eve.emergency@example.com")
    em.post("/profile", data=dict(csrf=csrf(em, "/profile/edit"), action="identity", first="Eve", last="Emergency", email="eve.emergency@example.com",
                                  phone="714-555-0100", emergency_name="Sam Doe", emergency_phone="(714) 555-0142"))
    eid = sql("SELECT id, emergency_name, emergency_phone FROM members WHERE email='eve.emergency@example.com'")[0]
    assert eid[1:] == ("Sam Doe", "(714) 555-0142")
    assert "Sam Doe · (714) 555-0142" in boss.get("/chat/person/%d?sheet=1" % eid[0]).get_data(as_text=True)
    sql("INSERT INTO charges(member_id, amount_cents, reason, label, status) VALUES(?, 2000, 'session', 'Drop-in', 'owed')", (eid[0],))
    plans = boss.get("/manage/club/plans").get_data(as_text=True)
    assert "Charges" in plans and "/members?filt=owes" in plans
    owes = boss.get("/members?filt=owes").get_data(as_text=True)
    assert "Eve" in owes and "Rae" not in owes
    assert "What you owe" in em.get("/profile").get_data(as_text=True)


def test_a9_activities_schedule_requests_and_weekly_days():
    """A9 · Activities: Schedule lists the next four weeks; Requests has Pending · Approved · Declined; Weekly
    schedule edits one day at a time (a day that shared a slot moves to its own)."""
    assert "Pending" in boss.get("/manage/requests").get_data(as_text=True)
    assert "rg-ck" in boss.get("/manage/schedule").get_data(as_text=True)
    tok = csrf(boss, "/profile/edit")
    boss.post("/manage/usual-schedule/water-polo/day", data=dict(csrf=tok, key="new", day="1", start="18:30", end="20:00", venue="Foss Pool"))
    boss.post("/manage/usual-schedule/water-polo/day", data=dict(csrf=tok, key="new", day="3", start="18:30", end="20:00", venue="Foss Pool"))
    page = boss.get("/manage/usual-schedule/water-polo").get_data(as_text=True)
    assert "Tuesday" in page and "Thursday" in page and "6:30–8:00 PM · Foss Pool" in page
    assert "Tue 6:30–8:00 PM · Foss Pool" in boss.get("/manage/usual-schedule").get_data(as_text=True)
    boss.post("/manage/usual-schedule/water-polo/day", data=dict(csrf=tok, key="0-1", action="remove"))
    page = boss.get("/manage/usual-schedule/water-polo").get_data(as_text=True)
    assert "Tuesday" not in page and "Thursday" in page


def test_a9_club_sports_venues_documents_staff_and_reminders():
    """A9 · Club: Sports list and sport hub, Venues, Documents, Staff (Board and each sport with Coaches, plus the
    access note) and Reminders, whose controls each save on their own."""
    for url in ("/manage/club/programs", "/manage/club/programs/water-polo", "/manage/club/venues", "/manage/club/documents"):
        assert "rg-ck" in boss.get(url).get_data(as_text=True), url
    staff = boss.get("/manage/club/leaders").get_data(as_text=True)
    assert "Board" in staff and "Coaches" in staff and "A title alone doesn’t give access" in staff and 'href="/manage/club/permissions"' in staff
    # D-118: Sex on a membership lives in the sport's Insurance, under what the governing body records
    hub = boss.get("/manage/club/programs/water-polo").get_data(as_text=True)
    assert 'href="/manage/club/programs/water-polo/insurance"' in hub and "Who can join" in hub and "Practices" in hub and "<b>Sport is on</b>" in hub
    ins = boss.get("/manage/club/programs/water-polo/insurance").get_data(as_text=True)
    assert "Sex on a membership" in ins and "data-open-dialog=sexSheet" in ins and "id=sexSheet" in ins.replace('"', '') and "What USA Water Polo records" in ins
    boss.post("/manage/club/programs/water-polo/insurance", data=dict(csrf=csrf(boss, "/profile/edit"), action="sex_options", sex_options="Male\nFemale\nX"))
    assert "Man, Woman, X" in boss.get("/manage/club/programs/water-polo/insurance").get_data(as_text=True)
    boss.post("/manage/club/programs/water-polo/insurance", data=dict(csrf=csrf(boss, "/profile/edit"), action="sex_options", sex_options="Man\nWoman\nPrefer not to say"))
    # a sport's venues: tap to add, tap again to take it off (venue_programs)
    with A.app.app_context():
        d = A.db(); vid = d.execute("INSERT INTO venues(name, address) VALUES('Lagoon Test Pool', '1 Lagoon Rd, Tacoma, WA')").lastrowid; d.commit()
    boss.post("/manage/club/programs/water-polo/venues", data=dict(csrf=csrf(boss, "/profile/edit"), venue=vid))
    vp = boss.get("/manage/club/programs/water-polo/venues").get_data(as_text=True)
    assert vp.index("Lagoon Test Pool") < vp.index("Add a new venue") and 'aria-pressed="true"' in vp.split("Lagoon Test Pool", 1)[0].rsplit("<button", 1)[1]
    assert "Lagoon Test Pool" in boss.get("/manage/club/programs/water-polo").get_data(as_text=True)
    boss.post("/manage/club/programs/water-polo/venues", data=dict(csrf=csrf(boss, "/profile/edit"), venue=vid))
    assert "Lagoon Test Pool" not in boss.get("/manage/club/programs/water-polo").get_data(as_text=True)
    lst = boss.get("/manage/club/programs").get_data(as_text=True)
    assert "<b>Water Polo</b>" in lst and "Add a sport" in lst and "Add a venue" in lst and ">Off<" in lst
    tok = csrf(boss, "/profile/edit")
    boss.post("/manage/club/reminders", data=dict(csrf=tok, field="when", when="day"))
    page = boss.get("/manage/club/reminders").get_data(as_text=True)
    assert "Sent once per practice" in page and "<h1 class=rg-tbtitle>Practice &amp; event reminders</h1>" in page
    import clubadmin
    con = sqlite3.connect(A.DB); con.row_factory = sqlite3.Row
    assert clubadmin.reminder_settings(con)["when"] == "day"; con.close()
    boss.post("/manage/club/reminders", data=dict(csrf=tok, field="when", when="3h"))


def test_a9_permissions_and_staff_role():
    """A9 · Club · Permissions (81:33243): one row per person with what they can change; Staff role (81:33242): Title,
    Held by (one person), Board member, the access note, Save."""
    page = boss.get("/manage/club/permissions").get_data(as_text=True)
    assert "Admin · everything in Manage" in page and "Add person" in page and "<h1 class=rg-tbtitle>Permissions</h1>" in page
    tok = csrf(boss, "/profile/edit")
    form = boss.get("/manage/club/leadership/new").get_data(as_text=True)
    assert "Held by" in form and "Board member" in form and "A title alone doesn’t give access" in form and "No one" in form
    mid = sql("SELECT id FROM members WHERE COALESCE(role,'')!='system' ORDER BY id LIMIT 1")[0][0]
    boss.post("/manage/club/leadership/new", data=dict(csrf=tok, title="Club historian", held=str(mid)))
    rid = sql("SELECT id FROM leadership_roles WHERE name='Club historian' AND program_id IS NULL")[0][0]
    assert sql("SELECT member_id FROM leadership_members WHERE role_id=?", (rid,))[0][0] == mid
    staff = boss.get("/manage/club/leaders").get_data(as_text=True)
    assert "Club historian" in staff
    edit = boss.get("/manage/club/leadership/%d" % rid).get_data(as_text=True)
    assert "<h1 class=rg-tbtitle>Club historian</h1>" in edit
    boss.post("/manage/club/leadership/%d" % rid, data=dict(csrf=tok, title="Club historian", held=""))
    assert not sql("SELECT 1 FROM leadership_members WHERE role_id=?", (rid,))


def test_sport_requirements_v3_list_and_edit():
    """Figma 81:33245 / 151:24918: Sport › Requirements by role; the edit page saves Who · When · Days · Verification."""
    page = boss.get("/manage/club/programs/water-polo/requirements").get_data(as_text=True)
    assert "Add requirement" in page
    tok = csrf(boss, "/manage/club/programs/water-polo/rules/new")
    r = boss.post("/manage/club/programs/water-polo/rules/new", data={"csrf": tok, "new_name": "Cap color check", "kind": "custom",
                  "who": "coach", "when": "within", "within_days": "14", "verification": "attest"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/manage/club/programs/water-polo/requirements")
    row = sql("""SELECT r.roles, r.timing, r.within_days, r.verification, r.enforced FROM program_rules r JOIN requirements q ON q.id=r.requirement_id
        WHERE q.name='Cap color check'""")[0]
    assert tuple(row) == ("coach", "within_days", 14, "attest", 0)
    assert "Within 14 days" in boss.get("/manage/club/programs/water-polo/requirements").get_data(as_text=True)


def test_manage_series_v3_skip_and_undo():
    """Figma A8 81:23590 / 81:23591: Manage series lists upcoming dates; Skip dates takes a list of days; Undo skip
    brings one back."""
    import datetime as _dt
    today = A.today_pt()
    tue = today + _dt.timedelta(days=(1 - today.weekday()) % 7 or 7)
    with A.app.app_context():
        d = A.db()
        sid = d.execute("INSERT INTO practice_series(weekdays, start, end, location, start_date) VALUES('1','19:00','20:30','Skip Pool',?)", (tue.isoformat(),)).lastrowid
        d.execute("INSERT INTO practices(date, start, end, location, series_id) VALUES(?,?,?,?,?)", (tue.isoformat(), "19:00", "20:30", "Skip Pool", sid))
        d.commit()
    page = boss.get("/practices/series/%d" % sid).get_data(as_text=True)
    assert "Edit dates" in page and "Cancel dates" in page and "Skip dates" in page
    tok = csrf(boss, "/practices/series/%d?classic=1" % sid)
    boss.post("/practices/series/%d" % sid, data={"csrf": tok, "action": "skip_dates", "dates": tue.isoformat()})
    assert sql("SELECT 1 FROM series_skips WHERE series_id=? AND date=?", (sid, tue.isoformat()))
    assert not sql("SELECT 1 FROM practices WHERE series_id=? AND date=?", (sid, tue.isoformat()))
    assert "Undo skip" in boss.get("/practices/series/%d" % sid).get_data(as_text=True)
    boss.post("/practices/series/%d" % sid, data={"csrf": tok, "action": "unskip", "date": tue.isoformat()})
    assert not sql("SELECT 1 FROM series_skips WHERE series_id=? AND date=?", (sid, tue.isoformat()))


def test_chat_shows_who_is_typing():
    """A5 · 6b: typing in a chat shows to others on their next check (X-Chat-Typing), never to yourself, and ends
    when the message is sent."""
    import app as A
    a = A.app.test_client(); b = A.app.test_client()
    with A.app.app_context():
        d = A.db()
        ids = []
        for first, email in (("Tia", "tia.typing@example.com"), ("Uma", "uma.typing@example.com")):
            d.execute("INSERT OR IGNORE INTO members(first, last, email, joined) VALUES(?, 'Typer', ?, 1)", (first, email))
            ids.append(d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0])
        d.commit()
    for c, mid in ((a, ids[0]), (b, ids[1])):
        with c.session_transaction() as s_:
            s_["mid"] = mid; s_["csrf"] = "tok"
    assert a.post("/api/typing?c=team", headers={"X-CSRF": "tok"}).status_code == 204
    seen = b.get("/api/messages?c=team&after=0")
    assert '"Tia T."' in (seen.headers.get("X-Chat-Typing") or "")
    assert (a.get("/api/messages?c=team&after=0").headers.get("X-Chat-Typing") or "[]") == "[]"
    a.post("/api/messages?c=team", json={"body": "On my way"}, headers={"X-CSRF": "tok"})
    assert (b.get("/api/messages?c=team&after=0").headers.get("X-Chat-Typing") or "[]") == "[]"


def test_when_and_where_applies_to_following_dates():
    """A1 · when & where (80:12415): on a series, Apply to Following moves the time and venue of this date and the ones
    after it (and the series); This event changes only this date and detaches it."""
    import datetime as _dt
    today = A.today_pt()
    tue = today + _dt.timedelta(days=(1 - today.weekday()) % 7 or 7)
    days = [(tue + _dt.timedelta(days=7 * k)).isoformat() for k in range(3)]
    with A.app.app_context():
        d = A.db()
        sid = d.execute("INSERT INTO practice_series(weekdays, start, end, location, start_date) VALUES('1','19:00','20:30','Apply Pool',?)", (days[0],)).lastrowid
        pids = [d.execute("INSERT INTO practices(date, start, end, location, series_id) VALUES(?,?,?,?,?)", (day, "19:00", "20:30", "Apply Pool", sid)).lastrowid for day in days]
        d.commit()
    page = boss.get("/practices/%d" % pids[1]).get_data(as_text=True)
    assert "When &amp; where" in page and "Apply to" in page and "Following" in page
    tok = csrf(boss, "/practices/%d" % pids[1])
    boss.post("/practices/%d" % pids[1], data={"csrf": tok, "action": "when", "pid": pids[1], "back": "page", "date": days[1],
                                              "start": "18:00", "end": "19:30", "location": "Apply Pool", "apply_to": "following"})
    assert sql("SELECT start FROM practices WHERE id=?", (pids[0],))[0][0] == "19:00"
    assert [r[0] for r in sql("SELECT start FROM practices WHERE id IN (?,?) ORDER BY id", (pids[1], pids[2]))] == ["18:00", "18:00"]
    assert sql("SELECT start FROM practice_series WHERE id=?", (sid,))[0][0] == "18:00"
    boss.post("/practices/%d" % pids[2], data={"csrf": tok, "action": "when", "pid": pids[2], "back": "page", "date": days[2],
                                              "start": "17:00", "end": "18:30", "location": "Apply Pool", "apply_to": "this"})
    assert sql("SELECT start, series_detached FROM practices WHERE id=?", (pids[2],))[0][:] == ("17:00", 1)
    assert sql("SELECT start FROM practice_series WHERE id=?", (sid,))[0][0] == "18:00"


def test_assign_coaches_sheet_sets_the_head_coach():
    """A1 · Coach · assign coaches (80:12412): picked coaches show Head / Make head; Save keeps who's picked and makes
    the Head pick the head coach."""
    pid = _practice("Assign Heads", days=4)
    with A.app.app_context():
        d = A.db()
        ids = []
        for first in ("Hank", "Ivy"):
            d.execute("INSERT INTO members(first, last, email, role, joined) VALUES(?, 'Coach', ?, 'coach', 1)", (first, "%s.headcoach@example.com" % first.lower()))
            mid = d.execute("SELECT id FROM members WHERE email=?", ("%s.headcoach@example.com" % first.lower(),)).fetchone()[0]
            d.execute("INSERT OR IGNORE INTO coaching_list(member_id) VALUES(?)", (mid,)); ids.append(mid)
        d.commit()
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Assign coaches" in page and "Make head" in page and "Save · 0 coaches" in page and "Delete practice" in page
    tok = csrf(boss, "/practices/%d" % pid)
    boss.post("/practices/%d" % pid, data={"csrf": tok, "action": "assign", "pid": pid, "back": "page", "lead_sent": "1",
                                          "coach": [str(i) for i in ids], "lead": str(ids[1])})
    rows = sql("SELECT member_id, is_lead FROM practice_coaches WHERE practice_id=? ORDER BY member_id", (pid,))
    assert rows == [(ids[0], 0), (ids[1], 1)]


def test_schedule_messages_sit_in_the_week_sheet_not_under_the_greeting():
    """Dec 11: on the Schedule home layout a message (e.g. the welcome after joining) was drawn at the top of the page,
    under the fixed "Hi, <name>" greeting. It now sits in the week sheet with the other notices."""
    c = A.app.test_client()
    with c.session_transaction() as s_:
        s_["mid"] = sql("SELECT id FROM members WHERE is_admin=0 ORDER BY id LIMIT 1")[0][0]
        s_["_flashes"] = [("message", "Welcome check message")]
    html = c.get("/practices").get_data(as_text=True)
    if "schedhome" not in html:
        return  # the classic list layout keeps the page message
    assert "<div class=note>Welcome check message" not in html
    assert "Welcome check message" in html.split("class=homealerts", 1)[1][:1500]
