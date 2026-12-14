"""Settings › Leave <group> (was Delete account, Dec 14, 2026). The screen says what happens and it happens: the person
comes off this group's roster, chats and schedule (removed_at, like D-116); nothing is deleted; signing in again offers
Rejoin. Run: .venv/bin/python -m pytest -q test_leave_group.py"""
import os, re, sqlite3, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A
import people_time


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="7145550100"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB); rows = con.execute(q, args).fetchall(); con.commit(); con.close(); return rows


def mid_of(email):
    return sql("SELECT id FROM members WHERE email=?", (email,))[0][0]


def as_member(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


boss = join("Boss", "One", "boss@example.com")


def roster():
    with A.app.app_context():
        return A._joined_count(A.db())


def test_settings_says_leave_and_promises_no_delete():
    c = join("Lena", "Look", "lena@example.com")
    page = c.get("/settings").get_data(as_text=True)
    assert "Leave Grunions?" in page and ">Leave Grunions<" in page and 'action="/profile/leave"' in page
    assert "Your account, your history here and your other groups stay" in page
    for gone in ("Delete account", "Delete your account?", "are deleted", "every other club", "Type DELETE"):
        assert gone not in page


def test_leaving_takes_them_off_the_roster_deletes_nothing_and_sticks():
    c = join("Lou", "Leaver", "lou@example.com")
    mid = mid_of("lou@example.com")
    day = (A.today_pt()).isoformat()
    pid = sql("INSERT INTO practices(date,start,end,location) VALUES(?,?,?,?) RETURNING id", (day, "19:00", "20:30", "Leave Field"))[0][0]
    sql("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, mid))
    sql("INSERT INTO checkins(member_id, practice_date) VALUES(?,?)", (mid, day))
    before = sql("SELECT (SELECT COUNT(*) FROM rsvps WHERE member_id=?), (SELECT COUNT(*) FROM checkins WHERE member_id=?), "
                 "(SELECT COUNT(*) FROM members WHERE id=?)", (mid, mid, mid))
    n = roster()
    r = c.post("/profile/leave", data={"csrf": csrf(c, "/settings")})
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    assert "/login" in c.get("/practices").headers["Location"]  # signed out
    boss.get("/manage")  # another request opens the database again (migrate_members runs)
    assert sql("SELECT removed_why, removed_at IS NOT NULL, email, first FROM members WHERE id=?", (mid,)) == [("left", 1, "lou@example.com", "Lou")]
    assert roster() == n - 1
    assert sql("SELECT (SELECT COUNT(*) FROM rsvps WHERE member_id=?), (SELECT COUNT(*) FROM checkins WHERE member_id=?), "
               "(SELECT COUNT(*) FROM members WHERE id=?)", (mid, mid, mid)) == before


def test_signing_in_again_offers_rejoin_and_rejoin_brings_them_back():
    mid = mid_of("lou@example.com")
    back = as_member(mid)
    assert back.get("/practices").headers["Location"].endswith("/rejoin")
    page = back.get("/rejoin").get_data(as_text=True)
    assert "You left Grunions" in page and "Rejoin Grunions" in page and "away a while" not in page
    n = roster()
    back.post("/rejoin", data={"csrf": csrf(back, "/rejoin")})
    assert sql("SELECT removed_at, removed_why FROM members WHERE id=?", (mid,)) == [(None, None)]
    assert roster() == n + 1 and back.get("/practices").status_code == 200


def test_the_old_delete_path_leaves_too():
    c = join("Del", "Old", "del@example.com")
    mid = mid_of("del@example.com")
    c.post("/profile/delete", data={"csrf": csrf(c, "/settings")})
    assert sql("SELECT removed_why FROM members WHERE id=?", (mid,)) == [("left",)]


def test_the_last_admin_cant_leave():
    mid = mid_of("boss@example.com")
    assert sql("SELECT COUNT(*) FROM members WHERE is_admin=1")[0][0] == 1
    r = boss.post("/profile/leave", data={"csrf": csrf(boss, "/settings")})
    assert r.headers["Location"].endswith("/settings")
    assert sql("SELECT removed_at FROM members WHERE id=?", (mid,)) == [(None,)]


def test_an_inactivity_removal_keeps_its_own_words():
    join("Ina", "Away", "ina@example.com")
    mid = mid_of("ina@example.com")
    sql("UPDATE members SET removed_at='2026-01-01' WHERE id=?", (mid,))
    page = as_member(mid).get("/rejoin").get_data(as_text=True)
    assert "You were away a while" in page and "You left" not in page
