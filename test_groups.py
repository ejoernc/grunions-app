"""Join a group (docs/features/join-groups.md, D-068 – D-076): pick one or more groups, check a private group's
6-digit code before it's added, one account form creates a member in each group's own database, a group's link
opens step 2, and Grunions' database is the default group and keeps working."""
import os
import re
import tempfile

_dir = tempfile.mkdtemp()
os.environ["GRUNIONS_DB"] = os.path.join(_dir, "grunions.db")
os.environ["REGULARS_PLATFORM_DB"] = os.path.join(_dir, "regulars.db")
os.environ["REGULARS_DEMO_GROUPS"] = "1"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import sqlite3
import app as A


import pytest as _pytest
@_pytest.fixture
def everything_on():
    """Everything and Discover are off on live (D-106); these tests cover those pages, so switch them on."""
    old = (A.SHOW_EVERYTHING, A.SHOW_DISCOVER); A.SHOW_EVERYTHING = A.SHOW_DISCOVER = True
    yield
    A.SHOW_EVERYTHING, A.SHOW_DISCOVER = old

import platform_groups


def csrf(c, path):
    return re.search(r'name="?csrf"? value="([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


def _account(c, email, first="Ana"):
    return c.post("/join", data=dict(csrf=csrf(c, "/login"), first=first, last="Kim", email=email, phone="1",
                                     birth_date="1990-04-12", gender_identity="woman"))


def _member(path, email):
    con = sqlite3.connect(path)
    try:
        return con.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()
    finally:
        con.close()


def _group_path(slug):
    con = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    try:
        return platform_groups.get(con, slug)["db_file"]
    finally:
        con.close()


def test_pick_lists_only_listed_groups_and_searches_them():
    c = A.app.test_client()
    page = c.get("/join").get_data(as_text=True)
    assert "Join a group" in page and "Pick one or more. You can join more later." in page
    assert "Surf City Masters" in page and "Harbor Seals" in page and "Bay Club Polo" not in page  # private: code only
    assert "Have a code?" in page and "data-join-search" in page and "Already a member?" in page


def test_wrong_code_says_so_and_adds_nothing():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="code", code="111 111")).get_data(as_text=True)
    assert "No group with that code. Check it with the group." in page and "Bay Club Polo" not in page


def test_right_code_shows_the_group_then_adds_it_checked():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="code", code="482 107")).get_data(as_text=True)
    assert "Is this your group?" in page and "Bay Club Polo" in page and "rg-gcard" in page and ">Private<" in page
    assert "Masters water polo for adults in San Diego." in page and "Code 482 107" in page
    page = c.post("/join", data=dict(csrf=tok, action="add", slug="bay-club-polo")).get_data(as_text=True)
    assert "Bay Club Polo added · add another code" in page
    assert re.search(r'value="?bay-club-polo"?[^>]*checked', page)
    assert "Next · 1" in page


def test_a_private_group_cannot_be_added_without_its_code():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="add", slug="bay-club-polo")).get_data(as_text=True)
    assert "Bay Club Polo" not in page
    r = c.post("/join", data=dict(csrf=tok, action="next", groups="bay-club-polo"))
    assert r.status_code == 200 and "Bay Club Polo" not in r.get_data(as_text=True)
    assert c.get("/join/bay-club-polo").status_code == 404
    assert c.get("/join/bay-club-polo?code=482107").status_code == 302


def test_one_account_form_joins_two_groups_in_their_own_databases():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    r = c.post("/join", data=dict(csrf=tok, action="next", groups=["grunions", "surf-city-masters"]))
    assert r.headers["Location"].endswith("/join?step=account")
    page = c.get("/join?step=account").get_data(as_text=True)
    assert "Join 2 groups" in page and "Surf City Masters" in page and page.count("rg-crest") >= 2
    _account(c, "two.groups@example.com")
    assert _member(A.DB, "two.groups@example.com")
    assert _member(_group_path("surf-city-masters"), "two.groups@example.com")
    con = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    assert {r["slug"] for r in platform_groups.groups_for(con, "two.groups@example.com")} == {"grunions", "surf-city-masters"}
    con.close()


def test_a_groups_link_opens_step_two_for_that_group():
    c = A.app.test_client()
    r = c.get("/join/harbor-seals")
    assert r.headers["Location"].endswith("/join?step=account")
    page = c.get("/join?step=account").get_data(as_text=True)
    assert "Join Harbor Seals" in page and "name=\"birth_date\"" in page
    _account(c, "seal@example.com", "Sam")
    assert _member(_group_path("harbor-seals"), "seal@example.com") and not _member(A.DB, "seal@example.com")


def test_under_18_stores_nothing_in_any_group():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    c.post("/join", data=dict(csrf=tok, action="next", groups=["grunions", "harbor-seals"]))
    kid = A.today_pt().replace(year=A.today_pt().year - 17).isoformat()
    page = c.post("/join", data=dict(csrf=tok, first="Kid", last="Young", email="kid2@example.com", phone="1", birth_date=kid)).get_data(as_text=True)
    assert "You must be 18 or older to join" in page
    assert not _member(A.DB, "kid2@example.com") and not _member(_group_path("harbor-seals"), "kid2@example.com")


def test_code_checks_are_limited():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    A._code_hits.clear()
    for _ in range(10):
        c.post("/join", data=dict(csrf=tok, action="code", code="999 999"))
    page = c.post("/join", data=dict(csrf=tok, action="code", code="482 107")).get_data(as_text=True)
    assert "No group with that code" in page and "Is this your group?" not in page
    A._code_hits.clear()


def test_intake_questions_get_a_page_per_group_after_the_account_step():
    path = _group_path("surf-city-masters")
    import sqlite3 as _s
    with A.app.test_request_context():
        conn = A.open_group_db("surf-city-masters")
        conn.execute("INSERT INTO intake_questions(prompt, kind, choices, required, sort) VALUES(?,?,?,?,1)",
                     ("Which level fits you?", "choice", "New to swimming\nSome experience\nCompetitive", 1))
        conn.execute("INSERT INTO intake_questions(prompt, kind, choices, required, sort) VALUES(?,?,?,?,2)",
                     ("Anything the coaches should know?", "short", "", 0))
        conn.commit(); conn.close()
    c = A.app.test_client()
    tok = csrf(c, "/join")
    c.post("/join", data=dict(csrf=tok, action="next", groups=["harbor-seals", "surf-city-masters"]))
    r = _account(c, "asks@example.com")
    assert r.headers["Location"].endswith("/join/questions")
    page = c.get("/join/questions").get_data(as_text=True)
    assert "A few questions" in page and "Surf City Masters · Questions" in page.replace("&amp;", "&")
    assert "Which level fits you?" in page and "Some experience" in page and "Sport questions, like insurance, come at your first practice." in page
    page = c.post("/join/questions", data=dict(csrf=csrf(c, "/join/questions"))).get_data(as_text=True)
    assert "Answer this one to finish joining" in page
    qid = re.search(r'name="?q(\d+)"? value="?Some experience', page).group(1)
    r = c.post("/join/questions", data={"csrf": csrf(c, "/join/questions"), "q" + qid: "Some experience"})
    assert r.headers["Location"].endswith("/join/questions")
    assert not c.get("/join/questions").headers.get("Location", "").endswith("/join/questions")
    con = _s.connect(path)
    mid = con.execute("SELECT id FROM members WHERE email='asks@example.com'").fetchone()[0]
    assert "Some experience" in con.execute("SELECT answers FROM intake_answers WHERE member_id=?", (mid,)).fetchone()[0]
    con.close()


def test_manage_intake_questions_page_and_editor():
    c = A.app.test_client()
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO members(first,last,email,is_admin,joined) VALUES('Ad','Min','intake.admin@example.com',1,1)")
        d.commit()
        mid = d.execute("SELECT id FROM members WHERE email='intake.admin@example.com'").fetchone()[0]
    with c.session_transaction() as s:
        s["mid"] = mid
    page = c.get("/manage/club/intake").get_data(as_text=True)
    assert "Asked when someone joins" in page and "Sport questions come at the first practice" in page and 'href="/manage/club/programs"' in page
    ed = c.get("/manage/club/intake/new").get_data(as_text=True)
    assert "Answer type" in ed and "Upload" not in ed
    c.post("/manage/club/intake/new", data=dict(csrf=csrf(c, "/manage/club/intake/new"), prompt="How did you hear about Grunions?", kind="choice", choices="A friend\nInstagram", required="1"))
    page = c.get("/manage/club/intake").get_data(as_text=True)
    assert "How did you hear about Grunions?" in page and "Pick from a list · required" in page


def _admin_client(email):
    c = A.app.test_client()
    with A.app.app_context():
        d = A.db()
        if not d.execute("SELECT 1 FROM members WHERE email=?", (email,)).fetchone():
            d.execute("INSERT INTO members(first,last,email,is_admin,joined) VALUES('Ad','Min',?,1,1)", (email,)); d.commit()
        mid = d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def test_group_search_goes_private_with_a_code_and_back():
    c = _admin_client("search.admin@example.com")
    page = c.get("/manage/club/group-search").get_data(as_text=True)
    assert "List Grunions in group search" in page and "On · anyone can find you by name, sport and city" in page and "Listed groups stay private" in page
    c.post("/manage/club/group-search", data=dict(csrf=csrf(c, "/manage/club/group-search"), action="listed"))
    page = c.get("/manage/club/group-search").get_data(as_text=True)
    assert "Off · people join with your code or QR" in page and "Join code" in page and "Copy code" in page
    con = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    code = platform_groups.get(con, "grunions")["join_code"]
    assert code and len(code) == 6 and "Grunions" not in A.app.test_client().get("/join").get_data(as_text=True).split("Have a code?")[0].split("Search groups")[1]
    c.post("/manage/club/group-search", data=dict(csrf=csrf(c, "/manage/club/group-search"), action="new_code"))
    assert platform_groups.get(con, "grunions")["join_code"] != code
    c.post("/manage/club/group-search", data=dict(csrf=csrf(c, "/manage/club/group-search"), action="listed", listed="1"))
    assert platform_groups.get(con, "grunions")["listed"] == 1
    con.close()
    assert "Group search" in c.get("/manage/widget").get_data(as_text=True)


def test_a_group_that_approves_new_members_keeps_them_read_only_until_approved():
    admin = _admin_client("approve.admin@example.com")
    admin.post("/manage/club/intake", data=dict(csrf=csrf(admin, "/manage/club/intake"), approve_new="1"))
    with A.app.app_context():
        d = A.db()
        pid = d.execute("INSERT INTO payment_plans(name, kind, active) VALUES('Club fee','fee',1)").lastrowid
        d.execute("INSERT INTO payment_prices(plan_id, amount_cents, effective_on) VALUES(?,6000,'2020-01-01')", (pid,))
        d.commit()
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["join_groups"] = ["grunions"]
    _account(c, "waits@example.com", "Wes")
    home = c.get("/practices").get_data(as_text=True)
    assert "Waiting for approval" in home and "class=\"" in home and " waiting" in home
    r = c.get("/chat")
    assert r.status_code == 302
    hub = admin.get("/manage").get_data(as_text=True)
    assert "1 join request" in hub and "/manage/join-requests" in hub
    with A.app.app_context():
        mid = A.db().execute("SELECT id FROM members WHERE email='waits@example.com'").fetchone()[0]
    sheet = admin.get("/manage/join-requests/%d" % mid).get_data(as_text=True)
    assert "Join request" in sheet and "Approve" in sheet and "Decline" in sheet and "$60" in sheet
    admin.post("/manage/join-requests/%d" % mid, data=dict(csrf=csrf(admin, "/manage/join-requests/%d" % mid), action="approve"))
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT approval FROM members WHERE id=?", (mid,)).fetchone()[0] == "approved"
        assert d.execute("SELECT amount_cents FROM charges WHERE member_id=? AND reason='club_fee'", (mid,)).fetchone()[0] == 6000
        d.execute("INSERT OR REPLACE INTO club_meta(key, value) VALUES('approve_new','0')"); d.commit()
    assert "Waiting for approval" not in c.get("/practices").get_data(as_text=True)


def test_signed_in_member_joins_another_group_from_its_link_and_switches():
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["join_groups"] = ["grunions"]
    _account(c, "hops@example.com", "Hal")
    with A.app.test_request_context():
        conn = A.open_group_db("harbor-seals")
        conn.execute("DELETE FROM intake_questions"); conn.commit(); conn.close()
    r = c.get("/join/harbor-seals")
    assert r.headers["Location"].endswith("/groups/harbor-seals")
    page = c.get("/groups/harbor-seals").get_data(as_text=True)
    assert "Join Harbor Seals" in page and "Your profile and records come with you." in page and "rg-gcard" in page
    c.post("/groups/harbor-seals", data=dict(csrf=csrf(c, "/groups/harbor-seals"), action="join"))
    assert _member(_group_path("harbor-seals"), "hops@example.com")
    menu = c.get("/practices").get_data(as_text=True)
    assert "YOUR GROUPS" in menu and "Harbor Seals" in menu and "/groups/grunions/switch" in menu
    c.get("/groups/grunions/switch")
    menu = c.get("/practices").get_data(as_text=True)
    assert "/groups/harbor-seals/switch" in menu


def test_profile_edits_show_in_every_group():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    c.post("/join", data=dict(csrf=tok, action="next", groups=["grunions", "harbor-seals"]))
    _account(c, "both@example.com", "Bea")
    c.post("/profile", data=dict(csrf=csrf(c, "/profile/edit"), action="identity", first="Bea", last="Kim",
                                 email="bea.new@example.com", phone="2065550199", preferred_first="Bee"))
    con = sqlite3.connect(_group_path("harbor-seals"))
    row = con.execute("SELECT phone, preferred_first FROM members WHERE email='bea.new@example.com'").fetchone()
    con.close()
    assert row and row[1] == "Bee" and "0199" in row[0]
    p = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    assert {r["slug"] for r in platform_groups.groups_for(p, "bea.new@example.com")} == {"grunions", "harbor-seals"}
    p.close()


def test_scheduled_jobs_run_once_per_group_against_its_own_database():
    seen = []
    def job():
        d = A.open_db()
        try:
            seen.append((getattr(A._bg, "slug", None), d.execute("PRAGMA database_list").fetchone()[2]))
        finally:
            d.close()
    A.each_group(job)
    slugs = {s for s, _ in seen}
    assert {"grunions", "surf-city-masters", "harbor-seals", "bay-club-polo"} <= slugs
    files = {s: f for s, f in seen}
    assert os.path.abspath(files["grunions"]) == os.path.abspath(A.DB) and files["harbor-seals"].endswith("harbor-seals.db")
    with A.app.app_context():
        A._bg.slug = "harbor-seals"
        try:
            assert A.org_name() == "Harbor Seals"
        finally:
            A._bg.slug = None


def _board_member(slug, email, first):
    """A Board-role person in one group's own database, and a client signed in there."""
    import grouproles
    with A.app.test_request_context():
        conn = A.open_group_db(slug)
        if not conn.execute("SELECT 1 FROM members WHERE email=?", (email,)).fetchone():
            conn.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES(?,?,?,?,1,1)", (first, "Board", email, "athlete"))
        mid = conn.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
        grouproles.ensure(conn)
        grouproles.assign(conn, mid, conn.execute("SELECT id FROM club_roles WHERE builtin='board'").fetchone()[0])
        conn.commit(); conn.close()
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid; s["group"] = slug
    return c, mid


def test_board_to_board_thread_across_clubs():
    """D-083: a club's board starts a thread, invites another club; that club's board joins; both boards chat in one
    thread, each message names its club; members of either club can't open it; a club can leave."""
    a, _ = _board_member("grunions", "boarda@example.com", "Ana")
    b, _ = _board_member("harbor-seals", "boardb@example.com", "Ben")
    r = a.post("/manage/club/threads/new", data=dict(csrf=csrf(a, "/manage/club/threads/new"), name="Bay Area boards",
                                                     about="League dates", who="boards"))
    key = r.headers["Location"].rsplit("/", 1)[1]
    assert key.startswith("xb:")
    a.post("/manage/club/threads/%s/invite" % key, data=dict(csrf=csrf(a, "/manage/club/threads/new"), club="harbor-seals"))
    assert "Invited · your board decides" in b.get("/manage/club/threads").get_data(as_text=True)
    assert b.get("/chat?c=%s" % key).status_code in (302, 403)  # not joined yet
    b.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(b, "/manage/club/threads/new"), action="accept"))
    a.post("/api/messages?c=%s" % key, json={"body": "Pool time Saturday?"}, headers={"X-CSRF": csrf(a, "/manage/club/threads/new")})
    got = b.get("/api/messages?c=%s" % key).get_json()
    assert got and got[-1]["body"] == "Pool time Saturday?" and " · " in got[-1]["who"] and not got[-1]["mine"]
    m = A.app.test_client()
    with A.app.test_request_context():
        conn = A.open_group_db("harbor-seals")
        conn.execute("INSERT OR IGNORE INTO members(first, last, email, role, joined) VALUES('Max','Member','maxm@example.com','athlete',1)")
        mid = conn.execute("SELECT id FROM members WHERE email='maxm@example.com'").fetchone()[0]; conn.commit(); conn.close()
    with m.session_transaction() as s:
        s["mid"] = mid; s["group"] = "harbor-seals"
    assert m.get("/api/messages?c=%s" % key).status_code == 403
    b.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(b, "/manage/club/threads/new"), action="leave"))
    assert b.get("/api/messages?c=%s" % key).status_code == 403


def test_each_group_has_its_own_public_schedule():
    """D-086: /widget?g=<slug> shows that group's published schedule to a signed-out visitor, its links stay on
    that group, and Website & sharing gives that group's embed and link."""
    import publicfeed
    with A.app.test_request_context():
        conn = A.open_group_db("harbor-seals")
        conn.execute("INSERT INTO practices(date, start, end, location) VALUES(date('now','+2 days'),'18:00','19:30','Seal Cove Pool')")
        w = dict(publicfeed.load(conn).get("widget") or {}, enabled=True, include_schedule=True)
        publicfeed.save_sections(conn, widget=w)
        conn.commit(); conn.close()
    c = A.app.test_client()
    r = c.get("/widget?g=harbor-seals")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "Seal Cove Pool" in html and "/join/harbor-seals" in html and '+"?g=harbor-seals"' in html
    assert "Seal Cove Pool" not in c.get("/widget").get_data(as_text=True)


def test_group_profile_saves_to_the_group_card():
    """D-088: Manage › Club › Group profile edits the name, city, color and About shown on the Group card."""
    c = admin_client() if "admin_client" in globals() else None
    if c is None:
        c, _ = _board_member("grunions", "profileadmin@example.com", "Pat")
    tok = csrf(c, "/manage/club/profile")
    c.post("/manage/club/profile", data=dict(csrf=tok, name="Grunions Water Polo", city="Huntington Beach", tone="sky", description="Adult water polo. All levels."))
    with A.app.test_request_context():
        row = A.platform_groups.get(A.platform_groups.connect(A.PLATFORM_DB), "grunions")
    assert (row["city"], row["tone"], row["description"]) == ("Huntington Beach", "sky", "Adult water polo. All levels.")
    assert "Huntington Beach" in c.get("/manage/club/profile").get_data(as_text=True)
    hub = c.get("/manage").get_data(as_text=True)  # D-120: the charts live in Manage › Insights; the old page redirects
    assert "id=insights" in hub and "Avg checked in" in hub and c.get("/manage/attendance").status_code == 302
    # D-117: a banner turns the card into Banner=Image everywhere it shows; the detail is the sports that are on · city
    import io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (900, 600), (30, 120, 200)).save(buf, "PNG"); buf.seek(0)
    page = c.get("/manage/club/profile").get_data(as_text=True)
    # D-128: Logo and Banner are rows that open their upload sheets (one multipart form each); no second big preview
    assert 'name=banner' in page and 'name=logo' in page and "enctype=multipart/form-data" in page and "<b>Sports</b>" in page
    assert "data-open-dialog=logoSheet" in page and "data-open-dialog=bannerSheet" in page and "<b>Logo</b>" in page
    c.post("/manage/club/profile/image", data={"csrf": csrf(c, "/manage/club/profile"), "kind": "banner", "banner": (buf, "banner.png")},
           content_type="multipart/form-data")
    page = c.get("/manage/club/profile").get_data(as_text=True)
    assert 'class="rg-gcard tone-sky img"' in page and "/group-banner/grunions?v=" in page
    assert A.app.test_client().get("/group-banner/grunions").status_code == 200  # public: Join and Discover show it too
    with A.app.app_context():
        line = A.on_sport_line(A.db())
    assert line and (line + " · Huntington Beach") in page
    # D-128: a logo fills the crest everywhere the Group card shows, and is public like the banner
    logo = io.BytesIO(); Image.new("RGBA", (300, 200), (200, 255, 60, 255)).save(logo, "PNG"); logo.seek(0)
    c.post("/manage/club/profile/image", data={"csrf": csrf(c, "/manage/club/profile"), "kind": "logo", "logo": (logo, "logo.png")},
           content_type="multipart/form-data")
    page = c.get("/manage/club/profile").get_data(as_text=True)
    assert 'class="rg-gccrest logo"' in page and "/group-logo/grunions?v=" in page
    got = A.app.test_client().get("/group-logo/grunions")
    assert got.status_code == 200
    with Image.open(io.BytesIO(got.data)) as im:
        assert im.size[0] == im.size[1] == 200  # center-cropped square
    # The nav crest and the crest menu's group row show the group's logo on its color, not the default sun
    team = c.get("/practices").get_data(as_text=True)
    face = re.search(r'<span class="nav3-crest-face"[^>]*>.*?</span></span>', team).group(0)
    assert 'style="--crest-tone:var(--team-sky)"' in face and 'class="nav3-photo" src="/group-logo/grunions?v=' in face
    assert re.search(r'<span class="crestmark team logo" style="background:var\(--team-sky\)"><img src="/group-logo/grunions\?v=', team)
    c.post("/manage/club/profile/image", data={"csrf": csrf(c, "/manage/club/profile"), "kind": "logo", "logo_clear": "1"}, content_type="multipart/form-data")
    c.post("/manage/club/profile/image", data={"csrf": csrf(c, "/manage/club/profile"), "kind": "banner", "banner_clear": "1"}, content_type="multipart/form-data")
    page = c.get("/manage/club/profile").get_data(as_text=True)
    assert 'tone-sky img"' not in page and 'rg-gccrest logo' not in page and A.app.test_client().get("/group-banner/grunions").status_code == 404
    # No logo: the nav crest is the group's color with its initials; Me keeps its own paper crest
    team = c.get("/practices").get_data(as_text=True)
    face = re.search(r'<span class="nav3-crest-face"[^>]*>.*?</span></span>', team).group(0)
    assert 'style="--crest-tone:var(--team-sky)"' in face and "nav3-photo" not in face and "crestmark team logo" not in team
    assert "--crest-tone" not in re.search(r'<span class="nav3-crest-face"[^>]*>', c.get("/calendar").get_data(as_text=True)).group(0)
    # D-128: City is searched; picking a place saves its region and country; the results are List rows
    A._CITY_CACHE["long b"] = [{"city": "Long Beach", "region": "California", "country": "United States", "label": "Long Beach, CA", "detail": "California, United States"}]
    rows = c.get("/manage/club/city-search?q=long b").get_data(as_text=True)
    assert 'data-city="Long Beach, CA"' in rows and "<b>Long Beach</b>" in rows and "California, United States" in rows
    assert 'data-city-search="/manage/club/city-search"' in page
    c.post("/manage/club/profile", data={"csrf": csrf(c, "/manage/club/profile"), "name": "Grunions Water Polo", "city": "Long Beach, CA",
                                         "region": "California", "country": "United States", "tone": "sky", "description": "Adult water polo. All levels."})
    with A.app.app_context():
        row = A.platform_groups.get(A.platform_groups.connect(A.PLATFORM_DB), "grunions")
    assert (row["city"], row["region"], row["country"]) == ("Long Beach, CA", "California", "United States")
    c.post("/manage/club/profile", data={"csrf": csrf(c, "/manage/club/profile"), "name": "Grunions Water Polo", "city": "Huntington Beach",
                                         "tone": "sky", "description": "Adult water polo. All levels."})


def test_public_team_page_turns_on_per_group():
    """D-091: a group's public team page (A10 Guest Group page) is off until Website & sharing turns it on; then
    /t/<slug> shows About (name, practices, who, board, Join), Schedule and Lineup to a signed-out visitor."""
    visitor = A.app.test_client()
    assert visitor.get("/t/harbor-seals").status_code == 404
    c, _ = _board_member("harbor-seals", "seals.board@example.com", "Sam")
    assert "Team page" in c.get("/manage/widget").get_data(as_text=True)
    tok = csrf(c, "/manage/widget")
    r = c.post("/manage/widget", data={"csrf": tok, "field": "team_page", "team_page": "1"}, headers={"X-Autosave": "1"})
    assert r.get_json()["ok"]
    with A.app.test_request_context():
        conn = A.open_group_db("harbor-seals")
        conn.execute("INSERT INTO practices(date, start, end, location) VALUES(date('now','+1 days'),'18:30','20:00','Seal Cove Pool')")
        conn.commit(); conn.close()
    about = visitor.get("/t/harbor-seals")
    html = about.get_data(as_text=True)
    assert about.status_code == 200 and 'data-place="visiting"' in html and "Board" in html and "Sam Board" in html
    assert "/join/harbor-seals" in html and "WHO" in html
    sched = visitor.get("/t/harbor-seals/schedule").get_data(as_text=True)
    assert "Seal Cove Pool" in sched and "Join to say Going" in sched and "/e/p-" in sched and "?g=harbor-seals" in sched
    assert visitor.get("/t/harbor-seals/lineup").status_code == 200
    assert "Share" in c.get("/manage/widget").get_data(as_text=True) and "/t/harbor-seals" in c.get("/manage/widget").get_data(as_text=True)
    c.post("/manage/widget", data={"csrf": tok, "field": "team_page", "team_page": "0"}, headers={"X-Autosave": "1"})
    assert visitor.get("/t/harbor-seals").status_code == 404


def test_visitor_messages_a_club_with_a_regulars_account():
    """D-093: someone in no club makes a Regulars account from a team page, messages the board (a thread that allows
    requests), the board answers from Requests, and the reply shows in the visitor's thread. Never a member row."""
    import visitors
    A.DEV_SHOW_LINKS = True
    board, _ = _board_member("harbor-seals", "seals.board2@example.com", "Bea")
    tok = csrf(board, "/manage/widget")
    board.post("/manage/widget", data={"csrf": tok, "field": "team_page", "team_page": "1"}, headers={"X-Autosave": "1"})
    v = A.app.test_client()
    about = v.get("/t/harbor-seals").get_data(as_text=True)
    assert "Message the board" in about and "/t/harbor-seals/message?to=board" in about
    r = v.get("/t/harbor-seals/message?to=board")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert "Make a Regulars account" in v.get("/login").get_data(as_text=True)
    page_ = v.get("/account/new").get_data(as_text=True)
    assert "Make your account" in page_ and "TO MESSAGE" in page_
    form = dict(csrf=csrf(v, "/account/new"), first="Jamie", last="Rivera", email="jamie.visitor@example.com", phone="1",
                birth_date="1992-05-06", gender_identity="woman")
    young = dict(form, birth_date=(A.today_pt().replace(year=A.today_pt().year - 16)).isoformat())
    assert "18 or older" in v.post("/account/new", data=young).get_data(as_text=True)
    assert v.post("/account/new", data=form).status_code == 302
    with v.session_transaction() as s_:
        link = s_["dev_link"]
    r = v.get(link[link.index("/a/"):])
    assert r.status_code == 302 and r.headers["Location"].endswith("/t/harbor-seals/message?to=board")
    sheet = v.get("/t/harbor-seals/message?to=board").get_data(as_text=True)
    assert "msgSheet" in sheet and "Message the board" in sheet
    r = v.post("/t/harbor-seals/message?to=board", data={"csrf": csrf(v, "/t/harbor-seals/message?to=board"), "to": "board",
                                                       "subject": "Trying a practice first?", "message": "Can I come before I join?"})
    rid = int(r.headers["Location"].rsplit("/", 1)[1].split("?")[0])
    assert "Message sent" in v.get("/messages/%d" % rid).get_data(as_text=True)
    assert _member(_group_path("harbor-seals"), "jamie.visitor@example.com") is None  # not a member of the club
    reqs = board.get("/chat?c=requests").get_data(as_text=True)
    assert "Trying a practice first?" in reqs and "Visitor" in reqs and "rg-count" in reqs  # unread for who answers
    with A.app.test_request_context():
        conn = A.open_group_db("harbor-seals")
        assert conn.execute("SELECT COUNT(*) FROM notices WHERE body LIKE '%Trying a practice first?%'").fetchone()[0] >= 1
        conn.close()
    t = board.get("/manage/visitor/%d" % rid).get_data(as_text=True)
    assert "Can I come before I join?" in t and "From Jamie Rivera · visitor" in t
    board.post("/manage/visitor/%d" % rid, data={"csrf": csrf(board, "/manage/visitor/%d" % rid), "body": "Come Tuesday at 6:30."})
    mine = v.get("/messages/%d" % rid).get_data(as_text=True)
    assert "Come Tuesday at 6:30." in mine and "picked this up" in mine
    inbox = v.get("/messages").get_data(as_text=True)  # no club: Me › Chat with just Chat, unread reply
    assert "Trying a practice first?" in inbox and 'data-place="me"' in inbox and "Requests" in inbox
    assert A.app.test_client().get("/messages/%d" % rid).status_code == 302  # signed out: sign in first
    other = A.app.test_client()
    with other.session_transaction() as s_:
        s_["acct"] = "someone.else@example.com"
    assert other.get("/messages/%d" % rid).status_code in (302, 404)



def test_member_sees_visitor_messages_and_requests_in_me_chat():
    """D-093: someone in a club sees their messages to other clubs under Requests in Me › Chat, with unread replies."""
    import visitors
    c, mid = _board_member("grunions", "roaming.member@example.com", "Rae")
    with A.app.test_request_context():
        xp = A.pf()
        rid = visitors.create(xp, "harbor-seals", "board", "roaming.member@example.com", "Rae Board", "Guest pass?", "Can I drop in?")
        visitors.reply(xp, rid, "club", "Bea Board", "Yes, Thursday.")
    html = c.get("/inbox?place=me").get_data(as_text=True)
    assert "Requests" in html and "Guest pass?" in html and "Bea: Yes, Thursday." in html
    assert c.get("/messages").status_code == 302  # in a club: Me › Chat is home for these
    t = c.get("/messages/%d" % rid).get_data(as_text=True)
    assert "Yes, Thursday." in t and "/inbox?place=me" in t and 'data-place="me"' in t
    with A.app.test_request_context():
        assert visitors.unread(A.pf(), rid, visitors.visitor_reader("roaming.member@example.com"), "visitor") == 0


def test_public_network_any_board_invites_approves_and_clubs_only_leave():
    """D-095: a network can be public; any member club's board can invite and approve; another club's board asks to
    join from the network page; the club that started it can leave like any other; team pages link to the network."""
    a, _ = _board_member("grunions", "neta@example.com", "Nia")
    b, _ = _board_member("harbor-seals", "netb@example.com", "Bo")
    c, _ = _board_member("surf-city-masters", "netc@example.com", "Cy")
    r = a.post("/manage/club/threads/new", data=dict(csrf=csrf(a, "/manage/club/threads/new"), name="Bay Area Masters",
                                                     about="Shared pool time", who="boards", visibility="public"))
    key = r.headers["Location"].rsplit("/", 1)[1]; tid = int(key.split(":")[1])
    a.post("/manage/club/threads/%s/invite" % key, data=dict(csrf=csrf(a, "/manage/club/threads/new"), club="harbor-seals"))
    b.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(b, "/manage/club/threads/new"), action="accept"))
    page = b.get("/manage/club/threads/%s" % key).get_data(as_text=True)  # a joined club, not the starter: full controls
    assert "Every board is equal" in page and "Invite a club" in page and "Leave network" in page and "Public · " in page
    pub = c.get("/n/%d" % tid).get_data(as_text=True)
    assert "Bay Area Masters" in pub and "Ask to join" in pub and "Harbor Seals" in pub
    c.post("/n/%d" % tid, data=dict(csrf=csrf(c, "/n/%d" % tid)))
    assert "Your club asked to join" in c.get("/n/%d" % tid).get_data(as_text=True)
    assert "Requests to join" in b.get("/manage/club/threads/%s" % key).get_data(as_text=True)
    b.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(b, "/manage/club/threads/new"), action="approve", club="surf-city-masters"))
    assert c.get("/api/messages?c=%s" % key).status_code == 200  # in, thanks to a board that didn't start it
    a.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(a, "/manage/club/threads/new"), action="leave"))
    assert a.get("/api/messages?c=%s" % key).status_code == 403 and b.get("/api/messages?c=%s" % key).status_code == 200
    a.post("/manage/widget", data={"csrf": csrf(a, "/manage/widget"), "field": "team_page", "team_page": "1"}, headers={"X-Autosave": "1"})
    b.post("/manage/widget", data={"csrf": csrf(b, "/manage/widget"), "field": "team_page", "team_page": "1"}, headers={"X-Autosave": "1"})
    assert "Part of Bay Area Masters" in A.app.test_client().get("/t/harbor-seals").get_data(as_text=True)
    b.post("/manage/club/threads/%s" % key, data=dict(csrf=csrf(b, "/manage/club/threads/new"), action="visibility", visibility="private"))
    assert A.app.test_client().get("/n/%d" % tid).status_code == 404


@_pytest.mark.usefixtures("everything_on")
def test_start_a_team_waits_for_regulars_approval():
    """D-097: someone starts a team from Discover; it waits in Regulars admin; approving creates the club and makes
    them its owner; only Regulars admins can open the admin area."""
    import clubstart
    asker, _ = _board_member("harbor-seals", "starter@example.com", "Sid")
    assert 'href="/start"' in asker.get("/discover").get_data(as_text=True)
    page_ = asker.get("/start").get_data(as_text=True)
    assert "Send for review" in page_ and "Use Regulars for our website" in page_
    r = asker.post("/start", data=dict(csrf=csrf(asker, "/start"), name="Squid Water Polo", sport=["water-polo", "swimming"],
                                       body_water_polo="USA Water Polo", city="Seattle", org_email="hello@squid.example.org", use_regulars_site="1"))
    assert r.status_code == 302 and "Squid Water Polo is in review" in asker.get("/start").get_data(as_text=True)
    assert asker.get("/regulars").status_code == 404  # not a Regulars admin
    boss = A.app.test_client()
    A.REGULARS_ADMINS.add("eli.regulars@example.com")
    with A.app.test_request_context():
        A.visitors.ensure(A.pf()); A.pf().execute("INSERT OR IGNORE INTO accounts(email, first, last) VALUES('eli.regulars@example.com','Eli','Joern')"); A.pf().commit()
        rid = clubstart.pending_for(A.pf(), "starter@example.com")["id"]
    with boss.session_transaction() as s_:
        s_["acct"] = "eli.regulars@example.com"
    assert "Squid Water Polo" in boss.get("/regulars").get_data(as_text=True)
    detail = boss.get("/regulars/teams/%d" % rid).get_data(as_text=True)
    assert "USA Water Polo" in detail and "Regulars hosts the page" in detail
    boss.post("/regulars/teams/%d" % rid, data=dict(csrf=csrf(boss, "/regulars/teams/%d" % rid), action="approve"))
    with A.app.test_request_context():
        g_ = A.platform_groups.get(A.pf(), "squid-water-polo")
        assert g_ and g_["public_page"] == 1 and g_["sport_line"] == "Water polo · Swimming"
        conn = A.open_group_db("squid-water-polo")
        owner = conn.execute("SELECT is_admin FROM members WHERE email='starter@example.com'").fetchone(); conn.close()
        assert owner and owner[0] == 1
    assert "No teams to approve" in boss.get("/regulars").get_data(as_text=True)
    page = boss.get("/regulars").get_data(as_text=True)  # A10 253:7565: one × bar at the top, no tab bar
    assert page.count("rg-sheethead") == 1 and "rg-tbtask" not in page and "<nav class=\"nav3" not in page and "from Discover" not in page
    start = boss.get("/start").get_data(as_text=True)
    assert start.count("rg-sheethead") == 1 and "rg-tbtask" not in start
    # Steps 2-3 (A10 81:81772 / 81:81773): Start a team opens the new team as its owner, people come from a paste
    # (matched by email, nothing removed), then the invite step; Open <team> finishes setup.
    r = asker.get("/start")
    assert r.status_code == 302 and r.headers["Location"].endswith("/manage/setup")
    step2 = asker.get("/manage/setup").get_data(as_text=True)
    assert "Upload a CSV" in step2 and "Paste a list" in step2 and "Start empty" in step2 and "Next: invite" in step2
    tok = csrf(asker, "/manage/setup")
    r = asker.post("/manage/setup", data=dict(csrf=tok, action="people", source="paste",
                                             paste="Name, Email\nAna Kim, ana@squid.example.org\nJordan Tate <jordan@squid.example.org>\nstarter@example.com"))
    assert r.headers["Location"].endswith("/manage/setup?step=invite")
    with A.app.test_request_context():
        conn = A.open_group_db("squid-water-polo")
        rows = [tuple(r) for r in conn.execute("SELECT first, last, joined FROM members WHERE email LIKE '%@squid.example.org' ORDER BY email")]
        owner = conn.execute("SELECT is_admin FROM members WHERE email='starter@example.com'").fetchone(); conn.close()
    assert rows == [("Ana", "Kim", 0), ("Jordan", "Tate", 0)] and owner[0] == 1  # the owner row is untouched
    step3 = asker.get("/manage/setup?step=invite").get_data(as_text=True)
    assert "2 people by email" in step3 and "/join/squid-water-polo" in step3 and "QR code" in step3 and "Open Squid" in step3
    r = asker.post("/manage/setup", data=dict(csrf=csrf(asker, "/manage/setup?step=invite"), action="done"))
    assert r.headers["Location"].endswith("/practices")
    assert asker.get("/start").status_code == 200  # set up: Start a team is the form again
