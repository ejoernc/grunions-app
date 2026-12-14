"""Slice 5 · who may edit an event (decision 2, Dec 14, 2026): the host and admins edit any event;
a coach edits only the practices they coach and asks an admin on anyone else's. Delete, duplicate and
assigning coaches stay with admins. Run: .venv/bin/python -m pytest -q test_slice5_who_edits.py"""
import os, re, sqlite3, tempfile, datetime as dt
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB); cur = con.execute(q, args); con.commit(); rows = cur.fetchall(); con.close(); return rows


boss = join("Boss", "One", "boss@example.com")
cam = join("Cam", "Coach", "cam@example.com")      # coaches the practice under test
cleo = join("Cleo", "Other", "cleo@example.com")   # coaches a different practice
rae = join("Rae", "Member", "rae@example.com")     # plays, coaches nothing
CAM, CLEO = (sql("SELECT id FROM members WHERE email=?", (e,))[0][0] for e in ("cam@example.com", "cleo@example.com"))
sql("UPDATE members SET role='coach' WHERE id IN (?,?)", (CAM, CLEO))


def _practice(title, days=3, series=None):
    day = (A.today_pt() + dt.timedelta(days=days)).isoformat()
    sql("INSERT INTO practices(date,start,end,location,sport,title,series_id) VALUES(?,?,?,?,?,?,?)",
        (day, "19:00", "20:30", "Bixby Park", "Volleyball", title, series))
    pid = sql("SELECT id FROM practices WHERE title=? AND date=?", (title, day))[0][0]
    sql("INSERT INTO practice_coaches(practice_id, member_id, is_lead) VALUES(?,?,1)", (pid, CAM))
    return pid


def _post(c, pid, **form):
    return c.post("/practices/%d" % pid, data=dict(csrf=csrf(c, "/practices/%d" % pid), pid=pid, back="page", **form))


def _when(pid):
    return sql("SELECT start, location FROM practices WHERE id=?", (pid,))[0]


def test_can_edit_practice_by_role():
    pid = _practice("Roles", 2)
    with A.app.test_request_context():
        get = lambda email: A.db().execute("SELECT * FROM members WHERE email=?", (email,)).fetchone()
        assert A.can_edit_practice(pid, get("boss@example.com"))
        assert A.can_edit_practice(pid, get("cam@example.com"))
        assert not A.can_edit_practice(pid, get("cleo@example.com"))
        assert not A.can_edit_practice(pid, get("rae@example.com"))
        assert not A.can_edit_practice(None, get("boss@example.com"))


def test_menu_shows_edit_to_admins_and_their_coaches_only():
    pid = _practice("Menu", 3)
    edit = "/practices/%d?edit=1" % pid
    for c in (boss, cam):
        page = c.get("/practices/%d" % pid).get_data(as_text=True)
        assert edit in page and "Ask an admin to change it" not in page
        assert 'data-open-dialog="cancel%d"' % pid in page and "id=cancel%d" % pid in page
        assert "id=pqWhen" in page or 'id="pqWhen"' in page
    dup = re.compile(r"lane=schedule&(amp;)?copy=%d\b" % pid)
    cam_page = cam.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Delete practice" not in cam_page and not dup.search(cam_page)
    boss_page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Delete practice" in boss_page and dup.search(boss_page)
    other = cleo.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Ask an admin to change it" in other and edit not in other and "id=cancel%d" % pid not in other
    assert edit not in rae.get("/practices/%d" % pid).get_data(as_text=True)


def test_edit_page_opens_for_their_coach_not_another():
    pid = _practice("Edit page", 4)
    assert "id=practiceForm" in cam.get("/practices/%d?edit=1" % pid).get_data(as_text=True)
    assert "id=practiceForm" not in cleo.get("/practices/%d?edit=1" % pid).get_data(as_text=True)


def test_their_coach_can_change_when_and_where_and_cancel():
    pid = _practice("Coach edits", 5)
    day = sql("SELECT date FROM practices WHERE id=?", (pid,))[0][0]
    assert _post(cam, pid, action="when", date=day, start="18:00", end="19:30", location="Recreation Park").status_code == 302
    assert _when(pid) == ("18:00", "Recreation Park")
    _post(cam, pid, action="levels")
    _post(cam, pid, action="cancel", reason="Court closed")
    assert sql("SELECT cancelled, cancel_reason FROM practices WHERE id=?", (pid,))[0] == (1, "Court closed")
    _post(cam, pid, action="restore")
    assert sql("SELECT cancelled FROM practices WHERE id=?", (pid,))[0][0] == 0


def test_another_coach_and_a_member_cannot_edit():
    pid = _practice("Not theirs", 6)
    day = sql("SELECT date FROM practices WHERE id=?", (pid,))[0][0]
    for c in (cleo, rae):
        for form in (dict(action="when", date=day, start="06:00", end="07:00", location="Elsewhere"),
                     dict(action="edit", date=day, start="06:00", end="07:00", location="Elsewhere"),
                     dict(action="cancel"), dict(action="restore"), dict(action="levels"), dict(action="divisions")):
            assert _post(c, pid, **form).status_code == 403, form
    assert _when(pid) == ("19:00", "Bixby Park")
    assert sql("SELECT cancelled FROM practices WHERE id=?", (pid,))[0][0] == 0


def test_delete_duplicate_and_assign_stay_with_admins():
    pid = _practice("Admin only", 8)
    for form in (dict(action="delete"), dict(action="duplicate"), dict(action="assign", coach=str(CLEO)), dict(action="skip")):
        assert _post(cam, pid, **form).status_code == 403, form
    assert sql("SELECT COUNT(*) FROM practices WHERE id=?", (pid,))[0][0] == 1
    _post(boss, pid, action="delete")
    assert sql("SELECT COUNT(*) FROM practices WHERE id=?", (pid,))[0][0] == 0


def test_coach_following_change_leaves_past_dates_alone():
    sql("INSERT INTO practice_series(id, weekdays, start, end, location, start_date, end_date) VALUES(901, '0', '19:00', '20:30', 'Bixby Park', ?, ?)",
        ((A.today_pt() - dt.timedelta(days=30)).isoformat(), (A.today_pt() + dt.timedelta(days=60)).isoformat()))
    past = _practice("Series", days=-9, series=901)
    now = _practice("Series", days=10, series=901)
    later = _practice("Series", days=17, series=901)
    day = sql("SELECT date FROM practices WHERE id=?", (now,))[0][0]
    _post(cam, now, action="when", date=day, start="18:00", end="19:30", location="Recreation Park", apply_to="following")
    assert _when(now) == _when(later) == ("18:00", "Recreation Park")
    assert _when(past) == ("19:00", "Bixby Park")


def test_menu_matches_figma_for_each_role():
    """A1 ⋯ menu: Copy link · Share · Edit practice (or Ask an admin) · Add to calendar, then Duplicate for admins;
    after the divider Cancel practice (Undo cancel once cancelled) and, for admins, Delete practice."""
    pid = _practice("Figma menu", 9)
    def menu(c):
        page = c.get("/practices/%d" % pid).get_data(as_text=True)
        body = page.split('id="pqMore"', 1)[1].split("</dialog>", 1)[0]
        return re.findall(r"<span class=rg-mlabel>([^<]+)</span>", body)
    assert menu(boss) == ["Copy link", "Share", "Edit practice", "Add to calendar", "Duplicate", "Cancel practice", "Delete practice"]
    assert menu(cam) == ["Copy link", "Share", "Edit practice", "Add to calendar", "Cancel practice"]
    assert menu(cleo) == ["Copy link", "Share", "Ask an admin to change it", "Add to calendar"]
    _post(cam, pid, action="cancel")
    assert menu(cam) == ["Copy link", "Share", "Edit practice", "Add to calendar", "Undo cancel"]
    _post(cam, pid, action="restore")
    assert cam.get("/practices/%d/event.ics" % pid).status_code == 200


def test_repeating_cancel_and_delete_ask_this_following_all():
    sql("INSERT INTO practice_series(id, weekdays, start, end, location, start_date) VALUES(902, '0', '19:00', '20:30', 'Bixby Park', ?)",
        (A.today_pt().isoformat(),))
    pid = _practice("Repeats", 11, series=902)
    page = boss.get("/practices/%d" % pid).get_data(as_text=True)
    cancel = page.split("id=cancel%d" % pid, 1)[1].split("</dialog>", 1)[0]
    delete = page.split("delete%d" % pid, 2)[2].split("</dialog>", 1)[0]
    for sheet in (cancel, delete):
        assert "<span>Apply to</span>" in sheet and all(w in sheet for w in ("This event", "Following", "All"))
        assert 'name="series_scope" value="once" checked' in sheet
    assert "Reason (optional)" in cancel and "Just this one" not in cancel and "’s practice?</h2>" in cancel
    assert "Delete %s’s practice?" % A.weekday_name(sql("SELECT date FROM practices WHERE id=?", (pid,))[0][0]) in page
