"""Slice 3 sport leads chats and the no-board state (D-159; Figma 328:24811, 328:24861, 328:24966, 328:24999,
328:25169). Each sport's leadership has its own chat, apart from its coaches chat: holding a role ticked for it puts
someone in it, admins can read it, and with requests on, members can ask that sport's leads. While nobody is on the
board, the board chat and Ask the board are off."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "leadsadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A
import leaders
import leads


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


def _role(program_id, name, permission, mid):
    import clubadmin
    with A.app.app_context():
        d = A.db(); clubadmin.ensure(d)
        rid = d.execute("INSERT INTO leadership_roles(program_id, name, permission, sort) VALUES(?,?,?,?)",
                        (program_id, name, permission, 1 if permission == "none" else 2)).lastrowid
        d.execute("INSERT INTO leadership_members(role_id, member_id) VALUES(?,?)", (rid, mid))
        d.commit()
        return rid


ADMIN = _member("Ana", admin=1)
HEAD = _member("Hana", "coach")
TITLE = _member("Sam")
MEMBER = _member("Milo")
LITE = _member("Marco")
with A.app.app_context():
    _p = A.db().execute("SELECT id, slug FROM programs ORDER BY id LIMIT 1").fetchone()
PID, SLUG = _p["id"], _p["slug"]
KEY = "lead:" + SLUG
HEAD_ROLE = _role(PID, "Head coach", "none", HEAD)
TITLE_ROLE = _role(PID, "Sport admin", "sport_admin", TITLE)
_role(None, "Lite", "admin_lite", LITE)


def _d():
    return A.db()


def test_holding_a_sport_role_puts_someone_in_its_leads_chat():
    with A.app.app_context():
        d = _d()
        ids = {m["id"] for m in leads.people(d, PID)}
        assert ids == {HEAD, TITLE}
        assert {m["id"] for m in leads.people(d, PID, "asked")} == {HEAD}  # Sport admin is a title: not asked by default
        assert [p["slug"] for p in leads.sports_of(d, A.db().execute("SELECT * FROM members WHERE id=?", (HEAD,)).fetchone())] == [SLUG]


def test_leads_chat_is_read_by_its_people_and_admins_only():
    assert _as(HEAD).get("/chat?c=" + KEY).status_code == 200
    assert _as(TITLE).get("/chat?c=" + KEY).status_code == 200
    assert _as(ADMIN).get("/chat?c=" + KEY).status_code == 200
    assert _as(MEMBER).get("/chat?c=" + KEY).status_code == 403
    lite = _as(LITE).get("/chat?c=" + KEY)
    assert lite.status_code == 403 and "Staff only" in lite.get_data(as_text=True)


def test_leads_chat_is_its_own_room_not_the_coaches_chat():
    page = _as(HEAD).get("/chat?c=" + KEY).get_data(as_text=True)
    assert "leads" in page.lower()
    with A.app.app_context():
        assert A.parse_channel(KEY) == KEY
        assert A.coach_channel(A.db(), SLUG) != KEY


def test_pushes_reach_the_leads_only():
    with A.app.app_context():
        ids = {m["id"] for m in A.chat_push_recipients(A.db(), KEY, HEAD)}
    assert ids == {TITLE}


def test_chat_list_shows_leadership_for_a_lead():
    page = _as(TITLE).get("/chat?view=list").get_data(as_text=True)
    assert "Leadership" in page and "leads</" in page.replace("</span>", "</")
    member = _as(MEMBER).get("/chat?view=list").get_data(as_text=True)
    assert "Leadership" not in member


def test_requests_are_off_until_turned_on_then_reach_who_answers():
    c = _as(MEMBER)
    page = c.get("/chat?view=list").get_data(as_text=True)
    assert "Sport leads" not in page and "data-to=leads" not in page
    tok = _csrf(c)
    r = c.post("/chat/requests", data={"csrf": tok, "audience": "leads", "lead_sport": SLUG, "message": "Hi"})
    assert r.status_code == 302
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM club_requests WHERE audience=?", (KEY,)).fetchone()
    # Admin turns requests on in Chat threads · <Sport> leads, both roles in it, Head coach answers.
    a = _as(ADMIN)
    tok = _csrf(a)
    r = a.post("/manage/club/threads/" + KEY, data={"csrf": tok, "chat": [str(HEAD_ROLE), str(TITLE_ROLE)], "requests": "1", "asked": [str(HEAD_ROLE)]})
    assert r.status_code == 302
    page = c.get("/chat?view=list").get_data(as_text=True)
    assert "Sport leads" in page and "data-to=leads" in page
    tok = _csrf(c)
    c.post("/chat/requests", data={"csrf": tok, "audience": "leads", "lead_sport": SLUG, "subject": "Gear", "message": "Spare ball?"})
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT * FROM club_requests WHERE audience=?", (KEY,)).fetchone()
        assert row is not None
        assert d.execute("SELECT 1 FROM notices WHERE member_id=? AND body LIKE 'New request%'", (HEAD,)).fetchone()
        assert not d.execute("SELECT 1 FROM notices WHERE member_id=? AND body LIKE 'New request%'", (TITLE,)).fetchone()
    assert _as(HEAD).get("/chat?c=req:%d" % row["id"]).status_code == 200
    assert _as(TITLE).get("/chat?c=req:%d" % row["id"]).status_code == 403
    head_list = _as(HEAD).get("/chat?view=list").get_data(as_text=True)
    assert "audience=%s" % KEY in head_list  # <Sport> requests under Leadership


def test_unticking_a_role_takes_its_people_out():
    a = _as(ADMIN)
    tok = _csrf(a)
    a.post("/manage/club/threads/" + KEY, data={"csrf": tok, "chat": [str(HEAD_ROLE)]})
    with A.app.app_context():
        assert {m["id"] for m in leads.people(A.db(), PID)} == {HEAD}
        assert not leads.requests_on(A.db(), SLUG)
    assert _as(TITLE).get("/chat?c=" + KEY).status_code == 403
    tok = _csrf(a)
    a.post("/manage/club/threads/" + KEY, data={"csrf": tok, "chat": [str(HEAD_ROLE), str(TITLE_ROLE)]})


def test_chat_threads_lists_and_edits_each_sports_leads_chat():
    a = _as(ADMIN)
    page = a.get("/manage/club/threads").get_data(as_text=True)
    assert "/manage/club/threads/" + KEY in page and "Head coach, Sport admin" in page
    edit = a.get("/manage/club/threads/" + KEY).get_data(as_text=True)
    for words in ("Roles in it", "Allow requests", "Who answers", "Sport leads are in it", "Admins can read it."):
        assert words in edit
    # Who answers lists the roles in it but Sport admin, a title (Figma 328:24861): one row, Head coach.
    who = edit.split("Who answers", 1)[1].split("Sport leads are in it", 1)[0]
    assert 'data-asked="%d"' % HEAD_ROLE in who and 'data-asked="%d"' % TITLE_ROLE not in who
    assert "in Ask the group" in edit and "Ask the club" not in edit
    assert _as(MEMBER).get("/manage/club/threads/" + KEY).status_code in (302, 403)


def test_no_board_yet_turns_off_the_board_chat_and_ask_the_board():
    with A.app.app_context():
        d = A.db()
        assert not leaders.board_people(d)
        assert not A.chat_enabled(d, "board")
    staff = _as(ADMIN).get("/manage/club/leaders?view=board").get_data(as_text=True)
    assert "No board yet" in staff
    sheet = _as(MEMBER).get("/chat?view=list").get_data(as_text=True)
    assert 'name="audience" value="board"' not in sheet
    c = _as(MEMBER)
    tok = _csrf(c)
    c.post("/chat/requests", data={"csrf": tok, "audience": "board", "message": "Anyone?"})
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM club_requests WHERE audience='board'").fetchone()


def test_a_board_member_turns_them_back_on():
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET board_member=1 WHERE id=?", (ADMIN,)); d.commit()
        assert A.chat_enabled(d, "board")
    sheet = _as(MEMBER).get("/chat?view=list").get_data(as_text=True)
    assert 'name="audience" value="board"' in sheet
    staff = _as(ADMIN).get("/manage/club/leaders?view=board").get_data(as_text=True)
    assert "No board yet" not in staff
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET board_member=0 WHERE id=?", (ADMIN,)); d.commit()


def test_sport_admin_never_answers_requests():
    # Sport admin is a title (D-157): even ticked under Who answers by a hand-made form, it doesn't answer.
    with A.app.app_context():
        d = A.db()
        p = leads.program(d, SLUG)
        was_on = leads.requests_on(d, SLUG)
        leads.save(d, p, [HEAD_ROLE, TITLE_ROLE], [TITLE_ROLE], True)
        d.commit()
        assert {m["id"] for m in leads.people(d, PID, "asked")} == {HEAD}  # nobody valid ticked: everyone who can answer
        leads.save(d, p, [HEAD_ROLE, TITLE_ROLE], [HEAD_ROLE], was_on)
        d.commit()
