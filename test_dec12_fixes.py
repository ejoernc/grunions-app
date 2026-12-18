"""Dec 12 fixes: segment slide (D-101), Lineup without All (D-102), birthdays 7 days out (D-103), Manage tiles (D-104),
Participants back, request bar buttons, chat seed. Run: .venv/bin/python -m pytest -q test_dec12_fixes.py"""
import os, re, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None)
import app as A
import components


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def test_segmented_control_has_one_sliding_pill():
    html = str(components.seg([("a", "One", "/x?t=a"), ("b", "Two", "/x?t=b")], "b"))
    assert html.count("rg-seg-slide") == 1 and 'aria-hidden=true' in html
    assert re.search(r"<a href=\"/x\?t=b\" class=on aria-current=page>Two</a>", html)


def test_slide_styles_share_the_main_nav_motion():
    css = A.ui.APP_CSS
    assert "--duration-slide: 280ms" in css
    assert re.search(r"\.rg-seg-slide\{[^}]*transition:left var\(--duration-slide\) var\(--easing-enter\)", css)
    assert re.search(r"\.nav3-slide\{[^}]*transition:left var\(--duration-slide\) var\(--easing-enter\)", css)
    # Without script the selected link keeps its own lime; the pill takes over only once placed.
    assert ".rg-seg a.on{background:var(--action-primary)" in css and ".rg-seg.slid a.on{background:transparent}" in css
    assert re.search(r"\.pqtabs\{[^}]*scroll-margin-top:calc\(var\(--toph,0px\) \+ 8px\)", css)


def test_script_slides_and_carries_the_pill_across_the_page_swap():
    js = A.ui.TABS
    for fn in ("function rgSegTap(", "function rgSegTake(", "function rgSegGive(", "rgSegTap(a, abs.hash);",
               "var segCarry=window.rgSegTake?rgSegTake():null;", "if(window.rgSegGive) rgSegGive(segCarry);"):
        assert fn in js, fn


def test_lineup_has_upcoming_and_past_only():
    boss = join("Boss", "One", "boss@example.com")
    page = boss.get("/lineup").get_data(as_text=True)
    assert "/lineup?when=upcoming" in page and "/lineup?when=past" in page
    assert "when=all" not in page and ">All<" not in page
    # An old ?when=all link opens Upcoming.
    old = boss.get("/lineup?when=all").get_data(as_text=True)
    assert re.search(r'href="/lineup\?when=upcoming[^"]*"[^>]*class=on|class=on[^>]*href="/lineup\?when=upcoming', old)


def test_birthday_seven_days_out_is_in_the_block():
    import sqlite3, datetime as dt
    join("Bday", "Seven", "bday7@example.com")
    with A.app.test_request_context():
        today = A.today_pt()
        bd = (today + dt.timedelta(days=7)).replace(year=1990) if not ((today + dt.timedelta(days=7)).month == 2 and (today + dt.timedelta(days=7)).day == 29) else dt.date(1992, 2, 29)
        con = sqlite3.connect(A.DB)
        con.execute("UPDATE members SET birth_date=?, show_birthday=1 WHERE email='bday7@example.com'", (bd.isoformat(),)); con.commit(); con.close()
        rows = A._email_live(A.db())({"kind": "birthdays"})
    assert [t for t, _w in rows if t.startswith("Bday")], rows


def test_participants_back_goes_to_manage_not_itself():
    import nav
    assert nav.parent("members", {}) == ("manage_home", {})
    assert nav.parent("members", {"view": "coaches"}) == ("members", {})
    assert nav.parent("expiring", {}) == ("members", {})


def test_request_bar_buttons_share_one_height():
    assert re.search(r"\.resolvebar button\{[^}]*height:36px;min-height:0", A.ui.APP_CSS)


def test_stat_tiles_fill_the_width_and_check_in_leads():
    css = A.ui.APP_CSS
    assert "html body .rg-stattiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}" in css
    assert "html body .rg-stattiles>.rg-stattile.wide{grid-column:1/-1}" in css and "flex:0 0 168px" not in css
    import inspect
    src = inspect.getsource(A.manage_hub_html)
    assert src.index("manage_checkin_tiles(d)") < src.index('for area in ("activities"')  # D-120: Check-in tiles come from their own helper


def test_chat_seed_is_read_from_the_template_content():
    # A <template>'s text is in .content; reading textContent gave "", so the thread waited for a fetch and
    # Seen by popped in after the messages (the flicker).
    assert "JSON.parse((chatSeedNode.content||chatSeedNode).textContent)" in A.ui.T["chat"] or \
           "JSON.parse((chatSeedNode.content||chatSeedNode).textContent)" in "".join(v for v in vars(A.ui).values() if isinstance(v, str))


def test_practice_first_tab_is_overview_with_practice_details():
    # D-160 (A1 Event page, Dec 18) replaced D-105's Info · Coaches · Rides · Chat
    src = A.ui.T["practice"]
    assert "('overview', 'Overview'), ('people', 'People'), ('rides', 'Rides'), ('chat', 'Chat')" in src and "('going', 'Going')" not in src
    overview = src[src.index("{% if pq_tab == 'overview' %}"):src.index("{% elif pq_tab == 'people' %}")]
    assert "rg_section('Practice details')" in overview and src.count("rg_section('Practice details')") == 1
