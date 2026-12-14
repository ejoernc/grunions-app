"""Slice 3 roles (Read me pick 1, Dec 14, 2026): Owner is one per group, has everything, can't be removed or lose
Admin, and alone hands ownership on. Admin lite runs activities, group settings and tools, never People, pricing and
charges, or the staff chats. Sport admin is a title and adds no access."""
import os
import re
import sqlite3
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "roleadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import pytest

import access
import app as A
import migrations


def _member(first, role="athlete", admin=0):
    email = "%s@example.com" % first.lower()
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO members(first, last, email, role, is_admin, joined) VALUES(?,?,?,?,?,1)", (first, "Tester", email, role, admin))
        mid = d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
        d.commit()
        return mid


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _csrf(c, path="/notifications"):
    return re.search(r'name=csrf value="([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


def _grant(mid, permission, program_id=None):
    import clubadmin
    with A.app.app_context():
        d = A.db(); clubadmin.ensure(d)
        rid = d.execute("INSERT INTO leadership_roles(program_id, name, permission, sort) VALUES(?,?,?,99)",
                        (program_id, "Test %s %d" % (permission, mid), permission)).lastrowid
        d.execute("INSERT INTO leadership_members(role_id, member_id) VALUES(?,?)", (rid, mid))
        d.commit()


OWNER = _member("Olive", admin=1)
ADMIN = _member("Ana", admin=1)
LITE = _member("Marco")
COACH = _member("Jess", "coach")
MEMBER = _member("Milo")
SPORTADMIN = _member("Sam")
_grant(LITE, "admin_lite")
with A.app.app_context():
    _d = A.db()
    access.set_owner(_d, OWNER)
    _sport = _d.execute("SELECT id FROM programs ORDER BY id LIMIT 1").fetchone()
    _d.commit()
if _sport:
    _grant(SPORTADMIN, "sport_admin", _sport[0])


# ---------- the migration ----------

def _raw_group(rows):
    path = tempfile.mktemp(suffix=".db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE members(id INTEGER PRIMARY KEY, first TEXT, is_admin INTEGER DEFAULT 0, role TEXT, removed_at TEXT)")
    c.executemany("INSERT INTO members(id, first, is_admin, role, removed_at) VALUES(?,?,?,?,?)", rows)
    c.commit()
    return c


def test_owner_starts_as_the_first_admin_still_on_the_roster():
    c = _raw_group([(1, "Gone", 1, "athlete", "2026-01-01"), (2, "Sys", 1, "system", None), (3, "Pat", 0, "athlete", None),
                    (4, "First", 1, "athlete", None), (5, "Second", 1, "athlete", None)])
    before = c.execute("SELECT * FROM members ORDER BY id").fetchall()
    migrations._group_owner(c)
    assert c.execute("SELECT id, member_id FROM group_owner").fetchall() == [(1, 4)]
    assert c.execute("SELECT * FROM members ORDER BY id").fetchall() == before  # no existing row changes
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("INSERT INTO group_owner(id, member_id) VALUES(2, 5)")  # one per group


def test_a_group_with_no_admin_gets_no_owner():
    c = _raw_group([(1, "Pat", 0, "athlete", None)])
    migrations._group_owner(c)
    assert c.execute("SELECT COUNT(*) FROM group_owner").fetchone()[0] == 0


# ---------- levels and areas ----------

def test_levels_and_areas():
    with A.app.app_context():
        d = A.db()
        def row(mid): return d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        assert [access.level(d, row(m)) for m in (OWNER, ADMIN, LITE, COACH, MEMBER)] == ["owner", "admin", "admin_lite", "coach", "member"]
        assert access.areas(d, row(OWNER)) == access.areas(d, row(ADMIN)) == {a for a, _, _ in access.AREAS}
        assert access.areas(d, row(LITE)) == {"activities", "club", "tools"}
        assert access.areas(d, row(COACH)) == set() and access.areas(d, row(MEMBER)) == set()
        assert access.can(d, row(OWNER), "transfer_ownership") and not access.can(d, row(ADMIN), "transfer_ownership")
        if _sport:  # Sport admin is a title: no area, no extra level
            assert access.level(d, row(SPORTADMIN)) == "member" and access.areas(d, row(SPORTADMIN)) == set()


def test_an_admin_can_switch_off_an_area_for_one_admin_lite_person():
    with A.app.app_context():
        d = A.db()
        access.set_lite_areas(d, LITE, ["activities", "club", "people"])  # people is never Admin lite's
        assert access.areas(d, d.execute("SELECT * FROM members WHERE id=?", (LITE,)).fetchone()) == {"activities", "club"}
        access.set_lite_areas(d, LITE, ["activities", "club", "tools"])
        d.commit()


# ---------- Admin lite in the app ----------

@pytest.mark.parametrize("path", ["/manage/club/venues", "/manage/club/programs", "/manage/club/profile", "/manage/club/documents",
                                  "/manage/club/automated", "/manage/widget", "/manage/email", "/manage/usual-schedule",
                                  "/manage/tools/qr", "/manage/tools/transfer", "/manage/tools/usage", "/manage/tools/weather",
                                  "/manage/area/club", "/manage/area/tools"])
def test_admin_lite_opens_group_settings_activities_and_tools(path):
    assert _as(LITE).get(path).status_code == 200, path


@pytest.mark.parametrize("path", ["/members", "/manage/area/people", "/manage/club/roles", "/manage/club/permissions"])
def test_admin_lite_gets_the_people_refusal(path):
    r = _as(LITE).get(path)
    body = r.get_data(as_text=True)
    assert r.status_code == 403 and "People is for admins" in body and "Back to Manage" in body


@pytest.mark.parametrize("path", ["/manage/club/plans", "/manage/club/threads", "/manage/club/contact"])
def test_admin_lite_cannot_open_pricing_or_staff_chat_settings(path):
    assert _as(LITE).get(path).status_code == 403


def test_admin_lite_gets_the_staff_only_refusal_in_the_coaches_and_board_chats():
    for ch in ("board", "coaches"):
        r = _as(LITE).get("/chat?c=" + ch)
        body = r.get_data(as_text=True)
        assert r.status_code == 403 and "Staff only" in body and "Back to chats" in body, ch


def test_admin_lite_manage_lists_only_their_areas():
    with A.app.test_request_context():
        from flask import g
        g.pop("me", None)
        A.session["mid"] = LITE
        rows = A._manage_catalog(A.db())
    areas = {r["area"] for r in rows}
    titles = {r["title"] for r in rows}
    assert "people" not in areas and {"activities", "club", "tools"} <= areas
    assert {"Sports", "Venues", "Documents", "Group profile", "QR codes", "Announcements", "Weekly schedule"} <= titles
    assert not titles & {"People", "Plans & payments", "Roles & permissions", "Chat threads", "Contact permissions", "Joining"}


def test_coach_and_member_still_cannot_open_group_settings():
    assert _as(COACH).get("/manage/club/venues").status_code == 403
    assert _as(MEMBER).get("/manage/tools/qr").status_code == 403


# ---------- Owner in the app ----------

def test_permissions_list_owner_first_and_no_sport_admin():
    body = _as(ADMIN).get("/manage/club/permissions").get_data(as_text=True)
    assert "Owner · everything, one per group" in body
    assert body.index("Owner · everything") < body.index("Admin · everything in Manage")
    assert "Admin lite · settings and tools, no money or staff chats" in body
    assert "Sport admin" not in body


def test_owner_and_admin_lite_pages():
    own = _as(OWNER).get("/manage/club/permissions/%d" % OWNER).get_data(as_text=True)
    assert "You own" in own and "Transfer ownership" in own and "Make Ana Tester the owner?" in own
    other = _as(ADMIN).get("/manage/club/permissions/%d" % OWNER).get_data(as_text=True)
    assert "Olive owns" in other and "Transfer ownership" not in other
    lite = _as(ADMIN).get("/manage/club/permissions/%d" % LITE).get_data(as_text=True)
    assert "Plans, group fees, Mark paid · Admin and Owner only" in lite and "Save" in lite


def test_an_admin_saves_admin_lite_areas():
    c = _as(ADMIN)
    r = c.post("/manage/club/permissions/%d" % LITE, data={"csrf": _csrf(c), "area": ["activities", "club"]})
    assert r.status_code == 302
    assert _as(LITE).get("/manage/tools/qr").status_code == 403
    c.post("/manage/club/permissions/%d" % LITE, data={"csrf": _csrf(c), "area": ["activities", "club", "tools"]})
    assert _as(LITE).get("/manage/tools/qr").status_code == 200


def test_role_word_says_owner():
    with A.app.app_context():
        d = A.db()
        assert A.club_role_word(d, d.execute("SELECT * FROM members WHERE id=?", (OWNER,)).fetchone()) == "Owner"


def test_the_owner_stays_an_admin_and_on_the_roster():
    c = _as(ADMIN)
    with A.app.app_context():
        import grouproles
        d = A.db()
        coach_role = d.execute("SELECT id FROM club_roles WHERE access='coach' ORDER BY id LIMIT 1").fetchone()[0]
        with pytest.raises(ValueError):
            grouproles.assign(d, OWNER, coach_role)
    c.post("/profile/%d/role" % OWNER, data={"csrf": _csrf(c), "role": "member"})
    c.post("/profile/%d/remove" % OWNER, data={"csrf": _csrf(c)})
    with A.app.app_context():
        row = A.db().execute("SELECT is_admin, joined FROM members WHERE id=?", (OWNER,)).fetchone()
    assert tuple(row) == (1, 1)
    o = _as(OWNER)
    o.post("/profile/leave", data={"csrf": _csrf(o)})
    with A.app.app_context():
        assert A.db().execute("SELECT removed_at FROM members WHERE id=?", (OWNER,)).fetchone()[0] is None


def test_only_the_owner_transfers_and_the_old_owner_stays_admin():
    a = _as(ADMIN)
    assert a.post("/manage/club/permissions/transfer", data={"csrf": _csrf(a), "to": str(ADMIN)}).status_code == 403
    o = _as(OWNER)
    assert o.post("/manage/club/permissions/transfer", data={"csrf": _csrf(o), "to": str(LITE)}).status_code == 302  # not an admin
    with A.app.app_context():
        assert access.owner_id(A.db()) == OWNER
    o.post("/manage/club/permissions/transfer", data={"csrf": _csrf(o), "to": str(ADMIN)})
    with A.app.app_context():
        d = A.db()
        assert access.owner_id(d) == ADMIN
        assert d.execute("SELECT is_admin FROM members WHERE id=?", (OWNER,)).fetchone()[0] == 1
