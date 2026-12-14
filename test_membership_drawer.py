"""Going drawer: membership fees start Dec 1. Shown to people without a membership, once; never blocks Going."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "memadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import sportspay


def _setup():
    with A.app.app_context():
        d = A.db()
        sportspay.ensure_schema(d)
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Pia','Player','pia@example.com','athlete',1)")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Mo','Member','mo@example.com','athlete',1)")
        d.execute("INSERT INTO practices(date, start, sport, cancelled) VALUES('2099-01-05','19:00','Water Polo',0)")
        pid = d.execute("SELECT MAX(id) FROM practices").fetchone()[0]
        ids = {r["email"]: r["id"] for r in d.execute("SELECT id, email FROM members")}
        plan = A._membership_plan(d, d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone())
        assert plan is not None, "seeded monthly plan with a Club Assistant link"
        sportspay.save_entitlement(d, ids["mo@example.com"], None, plan["id"], "active", "2026-01-01", "", "test")
        d.commit()
        return pid, ids, plan


PID, IDS, PLAN = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _csrf(c):
    return re.search(r'name=csrf value="([^"]+)"', c.get("/notifications").get_data(as_text=True)).group(1)


def test_drawer_shows_monthly_link_only_for_people_without_membership_and_only_once():
    pia = _as(IDS["pia@example.com"])
    j = pia.get("/api/membership/prompt?pid=%d" % PID).get_json()
    assert j["show"] and j["url"] == PLAN["external_url"] and j["start"] == "December 1, 2026"
    assert "/mo" in j["price"]
    assert _as(IDS["mo@example.com"]).get("/api/membership/prompt?pid=%d" % PID).get_json()["show"] is False
    r = pia.post("/membership/ack", data={"csrf": _csrf(pia), "action": "enabled", "pid": PID})
    assert r.status_code == 200
    assert pia.get("/api/membership/prompt?pid=%d" % PID).get_json()["show"] is False
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT note, status FROM payment_checks WHERE member_id=?", (IDS["pia@example.com"],)).fetchone()
        assert row and row["status"] == "pending" and "Enabled monthly" in row["note"]


def test_no_already_registered_choice():
    """D-021: paid members never see the drawer, so it has no "I've already registered", and the server refuses it."""
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Reg','Said','reg@example.com','athlete',1)")
        rid = d.execute("SELECT id FROM members WHERE email='reg@example.com'").fetchone()[0]
        d.commit()
    reg = _as(rid)
    j = reg.get("/api/membership/prompt?pid=%d" % PID).get_json()
    assert j["show"] and "already registered" not in j["html"] and "data-mem-registered" not in j["html"]
    assert "Enroll in membership" in j["html"] and "Not now" in j["html"]
    page = reg.get("/practices").get_data(as_text=True)
    assert "grunionsDuesGate" in page and "data-mem-registered" not in page
    assert reg.post("/membership/ack", data={"csrf": _csrf(reg), "action": "registered", "pid": PID}).status_code == 400
    assert reg.get("/api/membership/prompt?pid=%d" % PID).get_json()["show"] is True  # still asked next time
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM payment_checks WHERE member_id=?", (rid,)).fetchone()


def test_going_is_never_blocked_by_the_drawer():
    """The drawer is a nudge in the page. The server never turns Going into a payment step for it."""
    pia = _as(IDS["pia@example.com"])
    r = pia.post("/practices/%d" % PID, data={"csrf": _csrf(pia), "pid": PID, "action": "going"})
    assert r.status_code in (200, 302)
    assert "/participate" not in (r.headers.get("Location") or "")
    with A.app.app_context():
        assert not sportspay.require_rsvp(A.db())  # the hard payment gate stays off


def test_coaches_pass_follows_the_coach_switch_and_isnt_a_mark_paid_choice():
    import clubadmin
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        prog = d.execute("SELECT id, slug FROM programs WHERE slug='water-polo'").fetchone()
        if not prog:
            d.execute("INSERT INTO programs(slug, name, active) VALUES('water-polo','Water Polo',1)")
            prog = d.execute("SELECT id, slug FROM programs WHERE slug='water-polo'").fetchone()
        pid = d.execute("""INSERT INTO payment_plans(name, kind, active, audience, sports, activities)
            VALUES('Coaches Pass','monthly',1,'coaches','water-polo','')""").lastrowid
        d.execute("INSERT OR IGNORE INTO plan_programs(plan_id, program_id) VALUES(?,?)", (pid, prog["id"]))
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Cy','Coach','cy@example.com','coach',1)")
        cy = d.execute("SELECT id FROM members WHERE email='cy@example.com'").fetchone()[0]
        # Even a coaches pass marked by hand stops counting when Coach is turned off.
        sportspay.save_entitlement(d, cy, None, pid, "active", "2026-01-01", "", "given by hand")
        d.commit()
        today = A.today_pt().isoformat()
        assert clubadmin.has_monthly_membership(d, cy, today)
        assert clubadmin.payment_view(d, cy, today)["label"] == "Paid"
        d.execute("UPDATE members SET role='athlete' WHERE id=?", (cy,)); d.commit()
        assert not clubadmin.has_monthly_membership(d, cy, today)
        assert clubadmin.payment_view(d, cy, today)["label"] == "Unpaid"
        d.execute("UPDATE members SET role='coach' WHERE id=?", (cy,)); d.commit()
        assert clubadmin.has_monthly_membership(d, cy, today)  # back on: the pass applies again, nothing to pick
        names = [p["name"] for p in A._people_sheets(d)["member_plans"]]
        assert "Coaches Pass" not in names



def _admin_client():
    with A.app.app_context():
        d = A.db()
        aid = d.execute("SELECT id FROM members WHERE is_admin=1 LIMIT 1").fetchone()
        if not aid:
            d.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES('Ad','Min','memadmin@example.com','athlete',1,1)")
            d.commit()
            aid = d.execute("SELECT id FROM members WHERE is_admin=1 LIMIT 1").fetchone()
    return _as(aid[0])


def test_part_time_coach_is_a_coach_who_pays_like_a_member():
    """D-078: the group's Part-time coach role has coach access without the coaches' pass. Outside Manage they're a
    Coach; Manage names the role."""
    import clubadmin, grouproles
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        if not d.execute("SELECT 1 FROM payment_plans WHERE audience='coaches'").fetchone():
            d.execute("""INSERT INTO payment_plans(name, kind, active, audience, sports, activities)
                VALUES('Coaches Pass','monthly',1,'coaches','water-polo','')""")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Lu','Lite','lu@example.com','coach',1)")
        lu = d.execute("SELECT id FROM members WHERE email='lu@example.com'").fetchone()[0]
        part = d.execute("SELECT id FROM club_roles WHERE name='Part-time coach'").fetchone()[0]
        coach = d.execute("SELECT id FROM club_roles WHERE builtin='coach'").fetchone()[0]
        d.commit()
        assert clubadmin.auto_passes(d, lu, A.today_pt().isoformat())
    admin = _admin_client()
    assert "Part-time coach" in admin.get("/profile/%d" % lu).get_data(as_text=True)  # Change role lists the group's roles
    assert admin.post("/profile/%d/role" % lu, data={"csrf": _csrf(admin), "role": str(part)}).status_code == 302
    with A.app.app_context():
        d = A.db()
        m = d.execute("SELECT * FROM members WHERE id=?", (lu,)).fetchone()
        assert (m["role"], m["coach_lite"], m["is_admin"], m["role_id"]) == ("coach", 1, 0, part)
        assert not clubadmin.auto_passes(d, lu, A.today_pt().isoformat())
        assert A.club_role_word(d, m) == "Coach"  # members see Coach
        assert grouproles.name_of(d, m) == "Part-time coach"
        assert "Part-time coach · schedule and check-in, pays like a member" in A.permissions_html_v3(d)
    admin.post("/profile/%d/role" % lu, data={"csrf": _csrf(admin), "role": str(coach)})
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT coach_lite FROM members WHERE id=?", (lu,)).fetchone()[0] == 0
        assert clubadmin.auto_passes(d, lu, A.today_pt().isoformat())


def test_a_group_defines_its_own_roles():
    """Manage › Club › Roles: add a role with an access level and pass; turning the pass on updates its people;
    a role with people in it can't be deleted; default roles keep their access."""
    import clubadmin, grouproles
    admin = _admin_client()
    page = admin.get("/manage/club/roles").get_data(as_text=True)
    for word in ("Member", "Coach", "Part-time coach", "Admin", "New role"):
        assert word in page
    r = admin.post("/manage/club/roles/new", data={"csrf": _csrf(admin), "name": "Guest coach", "access": "coach"})
    assert r.status_code == 302
    with A.app.app_context():
        d = A.db()
        g = d.execute("SELECT * FROM club_roles WHERE name='Guest coach'").fetchone()
        assert g["access"] == "coach" and g["coach_pass"] == 0
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Gi','Guest','gi@example.com','athlete',1)")
        gi = d.execute("SELECT id FROM members WHERE email='gi@example.com'").fetchone()[0]
        grouproles.assign(d, gi, g["id"]); d.commit()
        assert not clubadmin.auto_passes(d, gi, A.today_pt().isoformat())
    admin.post("/manage/club/roles/%d" % g["id"], data={"csrf": _csrf(admin), "name": "Guest coach", "access": "coach", "coach_pass": "1"})
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT coach_lite FROM members WHERE id=?", (gi,)).fetchone()[0] == 0
        assert clubadmin.auto_passes(d, gi, A.today_pt().isoformat())
    admin.post("/manage/club/roles/%d" % g["id"], data={"csrf": _csrf(admin), "action": "delete"})
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM club_roles WHERE id=?", (g["id"],)).fetchone()  # still held: not deleted
        member = A.db().execute("SELECT id FROM club_roles WHERE builtin='member'").fetchone()[0]
    admin.post("/manage/club/roles/%d" % member, data={"csrf": _csrf(admin), "name": "Player", "access": "admin"})
    with A.app.app_context():
        row = A.db().execute("SELECT name, access FROM club_roles WHERE id=?", (member,)).fetchone()
        assert (row["name"], row["access"]) == ("Player", "member")  # renamed; a default role keeps its access



def test_board_is_a_role_and_threads_hold_several_roles():
    """D-079/D-080: Board is a default role (admin access). Manage › Club › Threads sets which roles are in each chat
    (several per thread) and which of them members can ask; admins aren't in the board chat unless ticked."""
    import grouproles
    admin = _admin_client()
    with A.app.app_context():
        d = A.db()
        ids = {r["builtin"] or r["name"]: r["id"] for r in grouproles.all_roles(d)}
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Bea','Board','bea@example.com','athlete',1)")
        bea = d.execute("SELECT id FROM members WHERE email='bea@example.com'").fetchone()[0]
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Pat','Part','pat@example.com','athlete',1)")
        pat = d.execute("SELECT id FROM members WHERE email='pat@example.com'").fetchone()[0]
        grouproles.assign(d, pat, ids["Part-time coach"]); d.commit()
    admin.post("/profile/%d/role" % bea, data={"csrf": _csrf(admin), "role": str(ids["board"])})
    page = admin.get("/manage/club/threads").get_data(as_text=True)
    assert "Coaches chat" in page and "Board chat" in page and "Coach, Part-time coach" in page
    with A.app.app_context():
        d = A.db()
        bm = d.execute("SELECT * FROM members WHERE id=?", (bea,)).fetchone()
        am = d.execute("SELECT * FROM members WHERE is_admin=1 AND COALESCE(board_member,0)=0 LIMIT 1").fetchone()
        assert bm["board_member"] == 1 and A.club_role_word(d, bm) == "Board" and A.is_board(bm)
        assert not A.is_board(am)  # admin isn't in the board chat by default
        pm = d.execute("SELECT * FROM members WHERE id=?", (pat,)).fetchone()
        assert grouproles.in_coach_thread(d, pm, "chat") and not grouproles.in_coach_thread(d, pm, "asked")
        assert A._request_visible({"member_id": 0, "audience": "coaches", "sport": ""}, pm) is False
    # Ask the coaches: tick Part-time coach too
    admin.post("/manage/club/threads/coaches", data={"csrf": _csrf(admin), "chat": [str(ids["coach"]), str(ids["Part-time coach"])],
                                                    "requests": "1", "asked": [str(ids["coach"]), str(ids["Part-time coach"])]})
    with A.app.app_context():
        d = A.db()
        pm = d.execute("SELECT * FROM members WHERE id=?", (pat,)).fetchone()
        assert grouproles.in_coach_thread(d, pm, "asked")


def test_new_thread_for_chosen_roles_with_ask():
    """D-081: Manage › Club › Threads › New thread: a chat for the roles ticked, and an Ask option when a role answers."""
    import grouproles
    admin = _admin_client()
    with A.app.app_context():
        d = A.db()
        ids = {r["builtin"] or r["name"]: r["id"] for r in grouproles.all_roles(d)}
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Ed','Events','ed@example.com','athlete',1)")
        ed = d.execute("SELECT id FROM members WHERE email='ed@example.com'").fetchone()[0]
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Mo','Member','mo.thread@example.com','athlete',1)")
        mo = d.execute("SELECT id FROM members WHERE email='mo.thread@example.com'").fetchone()[0]
        grouproles.assign(d, ed, ids["board"]); d.commit()
    r = admin.post("/manage/club/threads/new", data={"csrf": _csrf(admin), "name": "Events team",
                                                     "chat": [str(ids["board"])], "requests": "1", "asked": [str(ids["board"])]})
    assert r.status_code == 302
    assert "Events team" in admin.get("/manage/club/threads").get_data(as_text=True)
    with A.app.app_context():
        d = A.db()
        em = d.execute("SELECT * FROM members WHERE id=?", (ed,)).fetchone()
        mm = d.execute("SELECT * FROM members WHERE id=?", (mo,)).fetchone()
        assert grouproles.in_thread(d, em, "th:events-team") and not grouproles.in_thread(d, mm, "th:events-team")
        pushed = [m["id"] for m in A.chat_push_recipients(d, "th:events-team", 0)]
        assert ed in pushed and mo not in pushed
    member = _as(mo)
    assert member.get("/chat?c=th:events-team").status_code in (302, 403, 404)
    r = member.post("/chat/requests", data={"csrf": _csrf(member), "audience": "th:events-team", "message": "Can I help at the meet?"})
    assert r.status_code == 302
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT * FROM club_requests WHERE audience='th:events-team'").fetchone()
        em = d.execute("SELECT * FROM members WHERE id=?", (ed,)).fetchone()
        assert row and A._request_visible(row, em)
        assert A.request_dest(d, row) == "Events team"
    admin.post("/manage/club/threads/th:events-team", data={"csrf": _csrf(admin), "action": "delete"})
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM chat_channels WHERE slug='events-team' AND kind='thread'").fetchone()  # deleted, messages kept


def test_open_thread_and_board_relabel():
    """D-082: a thread can be open to everyone in the club, with an About; the Board role can be renamed (Leadership)
    but not deleted, and its labels follow."""
    import grouproles
    admin = _admin_client()
    admin.post("/manage/club/threads/new", data={"csrf": _csrf(admin), "name": "Open water", "about": "Swims and carpools", "who": "everyone"})
    with A.app.app_context():
        d = A.db()
        mm = d.execute("SELECT * FROM members WHERE email='mo.thread@example.com'").fetchone()
        assert grouproles.in_thread(d, mm, "th:open-water") and A.thread_blurb(d, "th:open-water") == "Swims and carpools"
        board = d.execute("SELECT id FROM club_roles WHERE builtin='board'").fetchone()[0]
    assert "Everyone in the club" in admin.get("/manage/club/threads").get_data(as_text=True)
    admin.post("/manage/club/roles/%d" % board, data={"csrf": _csrf(admin), "name": "Leadership", "access": "admin"})
    admin.post("/manage/club/roles/%d" % board, data={"csrf": _csrf(admin), "action": "delete"})
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT name FROM club_roles WHERE id=?", (board,)).fetchone()[0] == "Leadership"
        assert ("board", "Leadership chat", "Ask the leadership") in grouproles.all_threads(d)
        bea = d.execute("SELECT * FROM members WHERE email='bea@example.com'").fetchone()
        assert A.club_role_word(d, bea) == "Leadership"


def test_thread_allow_requests_toggle():
    """D-092: a thread takes requests only with Allow requests on; on with nobody ticked = everyone in it answers."""
    import grouproles
    admin = _admin_client()
    with A.app.app_context():
        ids = {r["builtin"] or r["name"]: r["id"] for r in grouproles.all_roles(A.db())}
    page_html = admin.get("/manage/club/threads/new").get_data(as_text=True)
    assert "Allow requests" in page_html and "Who answers" in page_html
    admin.post("/manage/club/threads/new", data={"csrf": _csrf(admin), "name": "Socials", "chat": [str(ids["board"])],
                                                 "asked": [str(ids["board"])]})  # toggle off: the tick is ignored
    with A.app.app_context():
        d = A.db()
        key = next(k for k, t, _a in grouproles.all_threads(d) if t == "Socials")
        assert grouproles.threads_of(d, ids["board"]).get(key) == (True, False)
    admin.post("/manage/club/threads/%s" % key, data={"csrf": _csrf(admin), "name": "Socials", "chat": [str(ids["board"])], "requests": "1"})
    with A.app.app_context():
        d = A.db()
        assert grouproles.threads_of(d, ids["board"]).get(key) == (True, True)
        assert key in [t[0] for t in grouproles.askable_threads(d)]


def test_deleting_a_thread_keeps_its_messages():
    """D-081 (Eli, Dec 11): deleting a thread takes it out of Chat and Threads, but its messages stay in the club's
    data; a new thread with the same name starts empty."""
    import grouproles
    admin = _admin_client()
    with A.app.app_context():
        ids = {r["builtin"] or r["name"]: r["id"] for r in grouproles.all_roles(A.db())}
    admin.post("/manage/club/threads/new", data={"csrf": _csrf(admin), "name": "Gear swap", "chat": [str(ids["board"])]})
    with A.app.app_context():
        d = A.db()
        key = next(k for k, t, _a in grouproles.all_threads(d) if t == "Gear swap")
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(1, 'Spare fins here', ?)", (key,)); d.commit()
    page = admin.get("/manage/club/threads/%s" % key).get_data(as_text=True)
    assert "Its messages are kept." in page
    admin.post("/manage/club/threads/%s" % key, data={"csrf": _csrf(admin), "action": "delete"})
    with A.app.app_context():
        d = A.db()
        assert key not in [k for k, _t, _a in grouproles.all_threads(d)]
        assert d.execute("SELECT COUNT(*) FROM messages WHERE channel=?", (key,)).fetchone()[0] == 1
    admin.post("/manage/club/threads/new", data={"csrf": _csrf(admin), "name": "Gear swap", "chat": [str(ids["board"])]})
    with A.app.app_context():
        d = A.db()
        again = next(k for k, t, _a in grouproles.all_threads(d) if t == "Gear swap")
        assert again != key and d.execute("SELECT COUNT(*) FROM messages WHERE channel=?", (again,)).fetchone()[0] == 0
