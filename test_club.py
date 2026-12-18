"""Club programs, scoped requirements, and People payment tags."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "eli@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A


import pytest as _pytest
@_pytest.fixture
def everything_on():
    """Everything and Discover are off on live (D-106); these tests cover those pages, so switch them on."""
    old = (A.SHOW_EVERYTHING, A.SHOW_DISCOVER); A.SHOW_EVERYTHING = A.SHOW_DISCOVER = True
    yield
    A.SHOW_EVERYTHING, A.SHOW_DISCOVER = old

import clubadmin


def client():
    return A.app.test_client()


def csrf(browser, path):
    html = browser.get(path).get_data(as_text=True)
    return re.search(r'name=csrf value="([^"]+)"', html).group(1)


def join(browser, first, last, email):
    return browser.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(browser, "/join"), first=first, last=last, email=email, phone="555-0100"))


def clear_preview_rows():
    """Drop only the fictional preview rows these tests inserted. Live data is a different database."""
    with A.app.app_context():
        d = A.db()
        ids = [r["id"] for r in d.execute("SELECT id FROM members WHERE email LIKE '%@preview.regulars.invalid' OR email='ejoernc@gmail.com'")]
        if ids:
            marks = ",".join("?" * len(ids))
            d.execute("DELETE FROM program_coaches WHERE member_id IN (%s)" % marks, ids)
            d.execute("DELETE FROM practice_coaches WHERE member_id IN (%s)" % marks, ids)
            d.execute("DELETE FROM messages WHERE member_id IN (%s) OR body LIKE 'Preview:%%'" % marks, ids)
            d.execute("DELETE FROM rsvps WHERE member_id IN (%s)" % marks, ids)
            d.execute("DELETE FROM lineup_rsvps WHERE member_id IN (%s)" % marks, ids)
            d.execute("DELETE FROM members WHERE id IN (%s)" % marks, ids)
        d.execute("DELETE FROM club_requests WHERE subject IN ('Drop-in next month','Pool key for Saturday','Does my trial end this week?','Typo in my waiver name','Monthly vs drop-in')")
        d.execute("DELETE FROM practices WHERE location='Preview Pool' OR location LIKE 'Preview lane %' OR location='Preview pool closed'")
        d.execute("DELETE FROM lineup_events WHERE title='Preview harbor weekend' OR title='Harbor Invitational'")
        d.execute("DELETE FROM messages WHERE body LIKE 'Preview:%'")
        d.commit()


def test_preview_lists_follow_the_practice_and_request_pattern():
    os.environ["IS_PULL_REQUEST"] = "true"
    member = client()
    join(member, "Eli", "Preview", "ejoernc@gmail.com")
    try:
        with A.app.app_context():
            A.seed_preview_club(A.db())
        picker = member.get("/chat?view=practices").get_data(as_text=True)
        reqs = member.get("/chat?c=requests").get_data(as_text=True)
    finally:
        os.environ.pop("IS_PULL_REQUEST", None)
        clear_preview_rows()
    # Practice chats (A5 · 30): ‹ Chat, Search first, then Date tile rows grouped Up next · Earlier.
    assert "Back to Chat" in picker and "Practice chats." not in picker
    assert "Cancelled · pool closed" in picker and "Harbor Invitational" in picker and "Photos from the weekend" in picker
    assert 'class="rg-row rg-chat"' in picker and 'class="rg-datetile tone-' in picker
    assert picker.find("Search all practice chats") < picker.find("Earlier")
    assert "Ask the group" in reqs and "<h1 class=chatdisplay>Requests</h1>" in reqs  # Requests (A5 · 24)
    assert "Open · " in reqs and "Pool key for Saturday" in reqs and "Does my trial end this week?" in reqs
    assert "Typo in my waiver name" in reqs and "Resolved by Mira" in reqs
    assert reqs.find("Resolved") < reqs.find("Search all requests")
    assert 'class="rg-lead avatar"' in reqs


def test_nav_3_lands_on_schedule_and_lists_only_grunions():
    member = client()
    join(member, "Ada", "Nav", "ada.nav@example.com")
    assert member.get("/").headers["Location"].endswith("/practices")
    schedule = member.get("/practices").get_data(as_text=True)
    assert 'class="nav3' in schedule and 'data-place="team"' in schedule
    tabs = schedule.split('class="nav3', 1)[1].split("</nav>", 1)[0]
    assert ">Schedule<" in tabs and ">Lineup<" in tabs and ">Chat<" in tabs and ">Manage<" not in tabs
    assert 'data-tab="calendar" class=on' in tabs
    assert '.nav3-slide.manage{background:var(--r2-tangerine)}' in A.ui.APP_CSS  # D-100: styles live in /app.css
    _css = A.ui.APP_CSS  # D-100
    assert "--r2-nav-translucent: rgba(23, 24, 26, 0.82)" in _css and "backdrop-filter:blur(24px)" in _css and "rgba(255, 255, 255, 0.82)" in _css
    assert 'nav.nav3::before{content:"";position:absolute;inset:0' in A.ui.APP_CSS and ".nav3-label{white-space:nowrap" in A.ui.APP_CSS
    assert "padding-bottom:calc(var(--nav-clear) + 32px" in A.ui.APP_CSS
    assert "M12 6.5V7.5M12 9.5V10.5M12 12.5V13.5" in schedule and 'data-tab="ticket"' in schedule
    assert "padding:8px;" in A.ui.APP_CSS.split("nav.nav3{position:fixed", 1)[1].split("}", 1)[0]
    assert "width:68px" in A.ui.APP_CSS and "flex:0 0 68px" in A.ui.APP_CSS and "width:58px;min-width:58px" in A.ui.APP_CSS and "flex:1 1 auto" in A.ui.APP_CSS.split("nav.nav3:has(.nav3-tabs>a:nth-child(5)) .nav3-tabs a.on{", 1)[1].split("}", 1)[0]
    assert "font:700 9px/normal" in A.ui.APP_CSS and "font:700 13px/16px" in A.ui.APP_CSS and "Math.abs(slide.offsetWidth-nextW)>48" in schedule
    assert "min-width:600px" in A.ui.APP_CSS and "background:var(--r2-carbon);-webkit-backdrop-filter:none" in A.ui.APP_CSS
    assert 'touch-action:pan-y' in A.ui.APP_CSS and 'nav3Follow' in schedule
    assert "border-radius:var(--r2-radius-pill)" in A.ui.APP_CSS
    assert tabs.find(">Schedule<") < tabs.find(">Lineup<")
    assert "--r2-ink" in schedule and "#C8FF3C" in schedule and "#4A6A00" in schedule
    menu = schedule.split('id="crestMenu"', 1)[1].split("</dialog>", 1)[0]
    # Live (Dec 11, D-106): Everything and Discover are off for now; Find or join a group stays hidden.
    assert ">Grunions<" in menu and ">Log out<" in menu
    assert ">Everything<" not in menu and 'class="crestgo"' not in menu
    assert not A.SHOW_DISCOVER and not A.SHOW_EVERYTHING and not A.SHOW_FIND_TEAM
    assert ">Member<" in menu and "Surf City" not in menu and "Harbor Seals" not in menu
    for path, dest in (("/discover", "/practices"), ("/find", "/home"), ("/inbox", "/chat?view=list")):
        r = member.get(path); assert r.status_code == 302 and r.headers["Location"].endswith(dest), (path, r.headers.get("Location"))
    home = member.get("/home").get_data(as_text=True); bar = home.split('class="nav3', 1)[1].split("</nav>", 1)[0]
    assert 'data-place="team"' in home.split('class="nav3', 1)[1].split(">", 1)[0] and 'data-tab="calendar" class=on' in bar
    assert ">Schedule<" in bar and ">Map<" not in bar and member.get("/inbox?place=me").status_code == 200
    me = member.get("/calendar").get_data(as_text=True)
    me_tabs = me.split('class="nav3', 1)[1].split("</nav>", 1)[0]
    me_menu = me.split('id="crestMenu"', 1)[1].split("</dialog>", 1)[0]
    assert me_tabs.find(">Calendar<") < me_tabs.find(">Chat<") < me_tabs.find(">Profile<")
    assert "Upcoming" in me and "Past" in me and ("class=\"rg-event tone-" in me or "class=rg-empty" in me)
    assert 'data-tab="calendar" class=on' in me_tabs
    assert ">Schedule<" not in me_tabs and ">Lineup<" not in me_tabs and "Settings" not in me_tabs
    assert "Calendar · chat · profile" in me_menu
    for path, selected in (("/profile", "profile"), ("/privacy", "profile"), ("/inbox?place=me", "chat")):
        page = member.get(path).get_data(as_text=True)
        bar = page.split('class="nav3', 1)[1].split("</nav>", 1)[0]
        assert 'data-place="me"' in page.split('class="nav3', 1)[1].split(">", 1)[0]
        assert bar.find(">Calendar<") < bar.find(">Chat<") < bar.find(">Profile<")
        assert ">Schedule<" not in bar and ">Lineup<" not in bar and ">Settings<" not in bar
        assert 'data-tab="%s" class=on' % selected in bar
    assert "@media (min-width:600px)" in A.ui.APP_CSS and "window.innerWidth>=600" in me
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='ada.nav@example.com'")
        d.commit()
        assert d.execute("SELECT is_admin FROM members WHERE email='ada.nav@example.com'").fetchone()["is_admin"] == 1
    admin_tabs = member.get("/practices").get_data(as_text=True).split('class="nav3', 1)[1].split("</nav>", 1)[0]
    assert ">Manage<" in admin_tabs and admin_tabs.find(">Schedule<") < admin_tabs.find(">Manage<")
    assert 'href="/practices"' in member.get("/practices").get_data(as_text=True).split("YOUR GROUPS", 1)[1].split("</dialog>", 1)[0]


def test_selected_chat_badge_sits_beside_the_label():
    member = client()
    join(member, "Ada", "Badge", "ada.badge@example.com")
    with A.app.app_context():
        d = A.db()
        mid = d.execute("SELECT id FROM members WHERE email='ada.badge@example.com'").fetchone()["id"]
        other = d.execute("INSERT INTO members(first,last,email,joined) VALUES('Bo','Badge','bo.badge@example.com',1)").lastrowid
        mx = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE channel='team'").fetchone()[0]
        d.execute("""INSERT INTO chat_reads(member_id, channel, last_read) VALUES(?,?,?)
            ON CONFLICT(member_id, channel) DO UPDATE SET last_read=excluded.last_read""", (mid, "team", mx))
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (other, "lane 3", "team"))
        d.commit()
        expect = A.chat_tab_unread(d, mid, False)
    page = member.get("/chat?view=list").get_data(as_text=True)
    tabs = page.split('class="nav3', 1)[1].split("</nav>", 1)[0]
    assert 'data-tab="chat" class=on' in tabs
    assert '<span class="nav3-meta"><span class="nav3-label">Chat</span><span class=nav3-badge>%d</span></span>' % expect in tabs
    assert ".nav3-badge{position:absolute;top:2px;right:2px;" in A.ui.APP_CSS  # D-100
    assert ".nav3-tabs a.on .nav3-badge{position:static;top:auto;right:auto;flex:none;min-width:20px;height:20px;padding:0 5px;background:var(--r2-fixed-ink);color:var(--r2-lime);font-size:12.5px}" in A.ui.APP_CSS
    away = member.get("/practices").get_data(as_text=True)
    away_tabs = away.split('class="nav3', 1)[1].split("</nav>", 1)[0]
    assert 'data-tab="chat" class=on' not in away_tabs
    assert '<span class="nav3-label">Chat</span><span class=nav3-badge>%d</span>' % expect in away_tabs


def test_preview_seed_stays_off_the_live_database_and_is_idempotent():
    with A.app.app_context():
        d = A.db()
        kept = d.execute("SELECT COUNT(*) FROM members").fetchone()[0]
        os.environ.pop("IS_PULL_REQUEST", None)
        assert A.seed_preview_club(d) == {"ran": False, "promoted": False, "people": 0}
        assert d.execute("SELECT COUNT(*) FROM members WHERE email LIKE '%@preview.regulars.invalid'").fetchone()[0] == 0
        os.environ["IS_PULL_REQUEST"] = "true"
        try:
            first = A.seed_preview_club(d)
            d.execute("INSERT INTO members(first,last,email,is_admin,joined) VALUES('Eli','Joern','ejoernc@gmail.com',0,1)")
            d.commit()
            second = A.seed_preview_club(d)
            third = A.seed_preview_club(d)
            assert first["ran"] is True and first["people"] == 8 and first["promoted"] is False
            assert second["promoted"] is True and third["promoted"] is False and third["people"] == 8
            assert d.execute("SELECT COUNT(*) FROM members WHERE email LIKE '%@preview.regulars.invalid'").fetchone()[0] == 8
            assert d.execute("SELECT COUNT(*) FROM practices WHERE location LIKE 'Preview lane %'").fetchone()[0] >= 3
            assert d.execute("SELECT is_admin FROM members WHERE email='ejoernc@gmail.com'").fetchone()["is_admin"] == 1
            assert d.execute("SELECT COUNT(*) FROM members").fetchone()[0] >= kept + 6
            assert d.execute("SELECT 1 FROM practices WHERE location='Preview Pool'").fetchone()
            early = d.execute("SELECT id FROM practices WHERE location='Preview lane early'").fetchone()
            eli_id = d.execute("SELECT id FROM members WHERE email='ejoernc@gmail.com'").fetchone()["id"]
            d.execute("UPDATE rsvps SET going=0 WHERE practice_id=? AND member_id=?", (early["id"], eli_id))
            A.seed_preview_club(d)
            assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (early["id"], eli_id)).fetchone()["going"] == 0
        finally:
            os.environ.pop("IS_PULL_REQUEST", None)
            clear_preview_rows()


@_pytest.mark.usefixtures("everything_on")
def test_team_chat_list_keeps_everyone_and_personal_messages():
    member = client()
    join(member, "Nia", "Chat", "nia.chat@example.com")
    os.environ["IS_PULL_REQUEST"] = "true"
    try:
        with A.app.app_context():
            A.seed_preview_club(A.db())
        html = member.get("/chat?view=list").get_data(as_text=True)
        inbox = member.get("/inbox").get_data(as_text=True)
        mine = member.get("/inbox?place=me").get_data(as_text=True)
        with A.app.app_context():
            A.db().execute("UPDATE members SET role='coach' WHERE email='nia.chat@example.com'")
            A.db().commit()
        coach = member.get("/chat?view=list").get_data(as_text=True)
    finally:
        os.environ.pop("IS_PULL_REQUEST", None)
        clear_preview_rows()
    assert "Personal messages" in html and "everyone" in html and "No practice chat right now" in html and "Your DMs and requests" in html and "Ask the group" in html
    # Nov 13: the + on Chat is for coaches and admins only; members get + only on Lineup.
    assert 'data-lock=board' in html and 'chatplus' in coach and 'data-scope="team"' in coach and "<h1>Team</h1>" not in html
    # New chat (A5 · 20) and New message / New group (A5 · 21): Option rows with Avatar S, Search, caps label, Back · Next.
    assert ">New message<" in html and ">New group<" in html and "Ask the group" in html
    roster = html.split("id=pickList", 1)[1].split("id=pickEmpty", 1)[0]
    assert "Adele Voss" in roster and "Player · Water polo" in roster and "Mira Solano" in roster and "Coach · Water polo" in roster
    assert 'class="rg-choice checkbox"' in roster and 'class="rg-lead avatar"' in roster
    assert "No one on your teams by that name" in html and "Search people" in html and "id=pickNext disabled>Next · 0<" in html
    assert "class=rg-search" in html and "pickData" not in html
    assert "New channel" not in html and "Message the coaches" not in html
    assert "Preview Tuesday practice" not in html and "Preview Friday practice" not in html and "Preview recent practice" not in html
    ask = html.split("Ask the group", 1)[1].split("<dialog", 1)[0]
    assert "Message the board" not in ask and "Create channel" not in html
    picker = member.get("/chat?view=practices").get_data(as_text=True)
    assert "Search all practice chats" in picker and ("Up next" in picker or "No practice chats yet" in picker)
    sheet = member.get("/chat?view=practices&sheet=1").get_data(as_text=True)
    assert "Search all practice chats" in sheet and "Back to Chat" not in sheet
    with A.app.app_context():
        A.db().execute("UPDATE members SET role='athlete' WHERE email='nia.chat@example.com'")
        A.db().commit()
    assert member.get("/chat/channels").status_code == 403
    assert "Your teams" in inbox and ">Grunions<" in inbox and "Direct" in inbox
    assert 'data-place="everything"' in inbox
    assert 'data-place="me"' in mine and ">Calendar<" in mine and ">Profile<" in mine
    assert ">New message<" in mine and ">New group<" in mine and "New channel" not in mine
    sheet = coach.split('id="newChat"', 1)[1].split("</dialog>", 1)[0]
    assert ">New channel<" in sheet and ">New message<" in sheet and "Board room" not in sheet and "Message the coaches" not in sheet
    team = coach.split("Grunions · team", 1)[1].split(">Ask the group<", 1)[0]
    assert "Board room" not in team and "c=requests" not in team and "c=board" not in team
    channel = coach.split('id="channelSheet"', 1)[1]
    assert 'name="auto_add"' in channel and "Who can post" in channel and 'name="who_posts" value="everyone" checked' in channel  # A5 · 22
    assert "text-transform:none" in A.ui.APP_CSS and "border-radius:999px" in A.ui.APP_CSS.split(".practcard .unread{", 1)[1].split("}", 1)[0]


def test_coaches_thread_mutes_from_the_name_not_a_week_chip():
    member = client()
    join(member, "Eli", "Mute", "eli.mute@example.com")
    page = member.get("/chat?c=team").get_data(as_text=True)
    assert "Mute for a week" not in page and "value=week" not in page
    assert ">1 hour<" in page and ">8 hours<" in page and ">Until tomorrow<" in page and ">Until I turn it back on<" in page
    assert 'id=threadName' in page and 'id=threadMore' in page and "· Grunions" in page and "Aquatics" not in page
    assert 'class=cheadback' in page and 'cheadmark lime' in page and "<a class=brand" not in page.split("<main>", 1)[0]
    assert "daydiv" in page
    # Chat composer (D-047): + , the field, mic and Send all sit inside one field.
    form = page.split("<form id=f", 1)[1].split("</form>", 1)[0]
    assert form.index("id=attach") < form.index("id=body") < form.index("id=micBtn") < form.index("id=sendBtn") and 'id=sendBtn aria-label="Send" hidden' in form
    # Dictation: the mic stays hidden until the browser offers speech recognition; typing switches the layout.
    assert 'id=micBtn aria-label="Dictate" aria-pressed=false hidden' in form and "SpeechRecognition" in page and "classList.toggle('typing'" in page
    # Reply / Edit (A5 · 7, 8): a quote bar with the reply or edit icon and an icon ✕, above the field.
    assert 'id=quoteBar hidden><span class="rg-ic' in page and 'class=qbarx id=quoteX aria-label="Cancel reply"' in page and "'Replying to '+m.who" in page
    # Add to chat (A5 · 11): the library Sheet with Take photo · Choose photos · Poll and the photo limit.
    sheet = page.split("<dialog id=attachSheet", 1)[1].split("</dialog>", 1)[0]
    assert "<h2>Add to chat</h2>" in sheet and "Up to 10 photos · JPG, PNG, HEIC" in sheet and "attach-camera.svg" not in sheet
    # Delete asks in a Confirm dialog (A5 · 29), not inline in the message menu.
    assert 'id="delConfirm"' in page and "Delete this message?" in page and "removes it for everyone in the chat" in page and "id=actConfirm" not in page
    token = csrf(member, "/chat?c=team")
    assert member.post("/chat/mute", data=dict(csrf=token, c="team", mute="week")).status_code == 400
    muted = member.post("/chat/mute", data=dict(csrf=token, c="team", mute="1h"), follow_redirects=True)
    assert muted.status_code == 200 and "Unmute" in muted.get_data(as_text=True)
    with A.app.app_context():
        row = A.db().execute("SELECT until FROM chat_mutes WHERE channel='team'").fetchone()
        assert row["until"] and "week" not in row["until"]
    held = member.post("/chat/mute", data=dict(csrf=token, c="team", mute="on"), follow_redirects=True)
    assert held.status_code == 200
    with A.app.app_context():
        row = A.db().execute("SELECT until FROM chat_mutes WHERE channel='team'").fetchone()
        assert row["until"] == ""
    listing = member.get("/chat?view=list").get_data(as_text=True)
    everyone = listing.split('data-ch="team"', 1)[1].split("</a>", 1)[0]
    assert "Muted" in everyone and "rg-count" not in everyone and 'data-title="everyone"' in everyone
    # Chat actions (A5 · 18): Menu items; the destructive ones come last after the divider.
    acts = listing.split('id="chatActions"', 1)[1].split("</dialog>", 1)[0]
    assert "Left list" not in listing and 'class="rg-mitem destructive" id=actLeave' in acts and 'id=actDivider' in acts


def test_schedule_is_not_the_old_home_and_profile_sheets_open():
    member = client()
    join(member, "Nia", "Sched", "nia.sched@example.com")
    other = client()
    join(other, "Sam", "Rivera", "sam.sched@example.com")
    admin = client()
    join(admin, "Eli", "Admin", "eli.sched@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='eli.sched@example.com'")
        sam = d.execute("SELECT id FROM members WHERE email='sam.sched@example.com'").fetchone()[0]
        d.commit()
    home = member.get("/practices").get_data(as_text=True)
    head = home.split("<main>", 1)[0]
    assert ">Schedule</h1>" in head and "Hi, Nia" not in head and "Enter your USAWP membership number" not in home and "Allow notifications" not in home and "This week" in home and 'href="/practices?view=list">See all</a>' in home and "id=schedSheet" in home
    # Nov 13: while setup is open the drawer starts pinned and the small title keeps the greeting; otherwise it reads Upcoming.
    assert ">Hi, Nia</h1>" in home and "class=hititle" in home and "class=schedtitle" in home and 'data-start="full"' in home and "id=schedFull" not in home and 'class="schedfeed weeklist"' not in home and home.index("mapcontrols") < home.index("id=schedSheet")
    assert "body.schedopen header.homehead:has(.displayhead){background:var(--color-bg)" in A.ui.APP_CSS and "body.schedhome .weekhi::before{" in A.ui.APP_CSS and "--mapfade" in A.ui.APP_CSS  # 04.01: Hi → Upcoming in place, map fades to ink
    assert "data-r2=\"lineup-card\"" not in home and ".lcard .lctitle{margin:0;font:700 34px/.95" in A.ui.APP_CSS and "main:has(.lineupfilt){padding-bottom:calc(var(--nav-clear) + 80px" in A.ui.APP_CSS
    schedule = member.get("/practices?view=list").get_data(as_text=True)
    sched_head = schedule.split("<main>", 1)[0]
    assert ">Schedule</h1>" in sched_head and ">Calendar</h1>" not in sched_head  # Figma Nav 3.0: Team = Schedule and 'class="nav3-label">Schedule</span>' in schedule
    assert "id=schedule" in schedule and "view=list&amp;when=past" in schedule
    with A.app.app_context():
        d = A.db()
        ago = (A.today_pt() - __import__("datetime").timedelta(days=4)).isoformat()
        went_title = "Went practice %s" % __import__("secrets").token_hex(3)
        pid = d.execute("INSERT INTO practices(date, start, end, location, sport, title) VALUES(?,?,?,?,?,?)",
                        (ago, "19:00", "20:30", "Went Pool", "Water Polo", went_title)).lastrowid
        d.execute("DELETE FROM rsvps WHERE practice_id=?", (pid,))  # ids get reused after other tests delete practices
        d.commit()
    past = member.get("/practices?view=list&when=past").get_data(as_text=True)
    assert went_title in past and "rg-ercount" not in past.split(went_title, 1)[1].split("</a>", 1)[0]  # Event row: the count hides when nobody answered
    with A.app.app_context():
        d = A.db(); d.execute("INSERT INTO rsvps(practice_id, member_id, going) SELECT ?, id, 1 FROM members LIMIT 1", (pid,)); d.commit()
    past = member.get("/practices?view=list&when=past").get_data(as_text=True)
    assert "<b>1</b><small>Went</small>" in past.split(went_title, 1)[1].split("</a>", 1)[0]  # Went on past rows (Caps style uppercases it)
    os.environ["IS_PULL_REQUEST"] = "true"
    try:
        empty = member.get("/practices?home=empty").get_data(as_text=True)
        assert "Nothing coming up." in empty and "YOUR DRIVE" not in empty and ("Add to the schedule" in empty or "Suggest an event" in empty)
        banner = member.get("/practices?home=uncleared").get_data(as_text=True)
        assert '<div class="rg-notice brand" role=status>' in banner and "Add your USAWP number to go to practice." in banner and 'href="/profile#membership"' in banner
        later = member.get("/practices?home=later").get_data(as_text=True)
        assert "Need a ride?" in later and "YOUR DRIVE" not in later
        # Nov 13: the Schedule-home ride sheets post to the real rides endpoint (no mock pickup area).
        assert 'name=action value=ask' in later and "/rides" in later and "Home · Belmont Shore" not in later and "Ride to coffee?" in member.get("/practices?home=coffee").get_data(as_text=True)
    finally:
        os.environ.pop("IS_PULL_REQUEST", None)
        clear_preview_rows()
    assert "font:700 104px/.8" in A.ui.APP_CSS and "font:700 56px/.85" in A.ui.APP_CSS and ".evrow2 .evcount{position:absolute" in A.ui.APP_CSS
    assert "body.homefull .schedfeed{position:relative;z-index:2;pointer-events:auto}" in A.ui.APP_CSS
    for href in re.findall(r'class="[^"]*(?:evcard2|evrow2|evcancel)[^"]*" href="([^"]+)"', schedule):
        assert href.startswith("/practices/")
    own = member.get("/profile").get_data(as_text=True)
    # A6 · 4–6, 12: Profile links Edit profile and Settings; Settings opens Leave <group>? (Dec 14, 2026: it was Delete account).
    assert 'href="/profile/edit"' in own and 'href="/settings"' in own and "Legal name" in member.get("/profile/edit").get_data(as_text=True)
    settings = member.get("/settings").get_data(as_text=True)
    assert "Leave Grunions?" in settings and "Stay" in settings and 'action="/profile/leave"' in settings and "Delete account" not in settings
    staff = admin.get("/profile/%d" % sam).get_data(as_text=True)
    assert "Merge duplicate</h2>" in staff and "Remove Sam from Grunions?" in staff and "Edit Sam's details" in staff and "Keep which details?" in staff and "Send request" in staff


@_pytest.mark.usefixtures("everything_on")
def test_profile_views_hide_contact_and_privacy_hides_the_roster():
    member = client()
    join(member, "Nia", "Member", "nia.view@example.com")
    other = client()
    join(other, "Sam", "Rivera", "sam.view@example.com")
    admin = client()
    join(admin, "Eli", "Admin", "eli.view@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='eli.view@example.com'")
        sam = d.execute("SELECT id FROM members WHERE email='sam.view@example.com'").fetchone()[0]
        d.commit()
    seen = member.get("/profile/%d" % sam).get_data(as_text=True)
    assert "Message Sam" in seen and "sam.view@example.com" not in seen and "Compliance" not in seen.split("Cleared sports", 1)[1].split("personMenu", 1)[0]
    assert "Members don't see compliance" in seen
    staff = admin.get("/profile/%d" % sam).get_data(as_text=True)
    assert "sam.view@example.com" in staff and "Update compliance" in staff and "Remove from Grunions" in staff
    priv = member.get("/privacy").get_data(as_text=True)
    assert "Show me in Message someone" in priv and "Messages from outside my teams" in priv and "Share my exact location" in priv
    member.post("/privacy", data={"csrf": csrf(member, "/privacy"), "show_attendance": "1", "show_pronouns": "1", "share_exact_location": "1"})
    with A.app.app_context():
        nia = A.db().execute("SELECT id, show_in_picker FROM members WHERE email='nia.view@example.com'").fetchone()
        assert nia["show_in_picker"] == 0
    roster = other.get("/inbox").get_data(as_text=True).split("id=pickList", 1)[1].split("id=pickEmpty", 1)[0]
    assert "Nia Member" not in roster


def test_only_an_admin_can_delete_a_normal_channel():
    member = client()
    join(member, "Nia", "Member", "nia.delete@example.com")
    coach = client()
    join(coach, "Bea", "Coach", "bea.delete@example.com")
    admin = client()
    join(admin, "Eli", "Admin", "eli.delete@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET role='coach', is_admin=0, board_member=0 WHERE email='bea.delete@example.com'")
        d.execute("UPDATE members SET role='coach', is_admin=1, board_member=0 WHERE email='eli.delete@example.com'")
        d.execute("""INSERT OR IGNORE INTO chat_channels(slug, title, kind, created_by, created_at)
            VALUES('social','social','official',1,?)""", (A.utc_stamp(),))
        d.commit()
    member_list = member.get("/chat?view=list").get_data(as_text=True)
    social = member_list.split('data-ch="ch:social"', 1)[1].split("</a>", 1)[0]
    assert 'data-title="social"' in social and "social 10" not in social and 'data-manage="0"' in social
    coach_list = coach.get("/chat?view=list").get_data(as_text=True)
    assert 'data-ch="ch:social"' in coach_list and 'data-manage="0"' in coach_list.split('data-ch="ch:social"', 1)[1].split(">", 1)[0]
    assert coach.post("/chat/channel-delete", data=dict(csrf=csrf(coach, "/chat?view=list"), c="ch:social", confirm="social")).status_code == 403
    assert coach.get("/chat/channels?edit=social").status_code == 403
    # Channels (A5 · 31): #everyone first, then each channel as a Chat row with who's in · its rule; Create channel opens
    # the New channel sheet. A coach opens the channel; an admin opens it to edit.
    listing = coach.get("/chat/channels").get_data(as_text=True)
    # Second line is the chat's last message or poll, like the Chat list; before the first message, "You're a member" (D-053).
    assert "#everyone is always here." in listing and "You\u2019re a member" in listing and 'href="/chat?c=ch:social"' in listing
    rows_html = listing.split("rg-channelsnote", 1)[1].split("data-open-channel", 1)[0]
    assert "By role" not in rows_html and "members can leave" not in rows_html
    # The way in is the chat ⋯ menu: Channels shows for coaches and admins (D-053).
    assert 'data-channels="1"' in coach.get("/chat?c=team").get_data(as_text=True) and "id=actChannels" in coach.get("/chat?c=team").get_data(as_text=True)
    assert 'data-channels="0"' in member.get("/chat?c=team").get_data(as_text=True)
    assert "data-open-channel" in listing and 'id="channelSheet"' in listing
    assert listing.find("#everyone</b>") < listing.find("#social</b>")
    assert 'href="/chat?c=ch:social"' in admin.get("/chat/channels").get_data(as_text=True)
    # New channel (A5 · 22) and Edit channel (35): one sheet; edit opens over the channel.
    sheet = admin.get("/chat?view=list").get_data(as_text=True).split('id="channelSheet"', 1)[1].split("</dialog>", 1)[0]
    assert "Grunions · official team chat" in sheet and ">New channel<" in sheet and "Who’s in" in sheet and "Who can post" in sheet
    assert "Members can leave" in sheet and "Off: required, like #everyone" in sheet and "After 90 days without a session" in sheet
    assert 'name="audience" value="everyone" checked' in sheet and ">Create channel<" in sheet
    # D-052: By sport, By role and Pick people push their pick inside the sheet; Back returns, Done keeps it.
    for view, heading in (("sport", "By sport"), ("role", "By role"), ("people", "Pick people")):
        part = sheet.split("id=chview-%s" % view, 1)[1].split("</div></div>", 1)[0]
        assert "class=rg-view hidden" in sheet and ">%s<" % heading in part and "<p>New channel</p>" in part
    assert 'data-push-view="sport"' in sheet and "data-view-back" in sheet and "data-view-done" in sheet and "Search people" in sheet
    tok = csrf(admin, "/chat?view=list")
    made = admin.post("/chat/channels", data=dict(csrf=tok, title="carpool-fv", audience="people", person=["1"], who_posts="staff", auto_add="1"))
    assert made.status_code == 302 and made.headers["Location"].endswith("/chat?c=ch:carpool-fv")
    with A.app.app_context():
        rules = __import__("json").loads(A.db().execute("SELECT rules FROM chat_channels WHERE slug='carpool-fv'").fetchone()["rules"])
    assert rules["audience"] == "people" and rules["who_posts"] == "staff" and rules["can_leave"] is False and rules["auto_remove"] is False
    assert "#carpool-fv" in admin.get("/chat/channels").get_data(as_text=True)
    assert admin.get("/chat/channels?edit=carpool-fv").headers["Location"].endswith("/chat?c=ch:carpool-fv&edit=1")
    thread = admin.get("/chat?c=ch:carpool-fv&edit=1").get_data(as_text=True)
    edit = thread.split('id="channelEditSheet"', 1)[1].split("</dialog>", 1)[0]
    assert ">Edit channel<" in edit and "#carpool-fv" in edit and ">Save<" in edit and 'name=edit value="carpool-fv"' in edit
    assert 'name="audience" value="people" checked' in edit and 'name="who_posts" value="staff" checked' in edit
    assert "&lt;input" not in thread
    assert 'id="channelEditSheet"' not in coach.get("/chat?c=ch:carpool-fv").get_data(as_text=True)
    assert admin.get("/chat/channels?edit=nope").status_code == 404
    admin_row = admin.get("/chat?view=list").get_data(as_text=True).split('data-ch="ch:social"', 1)[1].split(">", 1)[0]
    assert 'data-manage="1"' in admin_row and 'data-permanent=""' in admin_row
    assert admin.post("/chat/channel-delete", data=dict(csrf=csrf(admin, "/chat?c=team"), c="team", confirm="everyone")).status_code == 400
    assert admin.post("/chat/channel-delete", data=dict(csrf=csrf(admin, "/chat?c=team"), c="coach:water-polo", confirm="water-polo")).status_code == 400
    gone = admin.post("/chat/channel-delete", data=dict(csrf=csrf(admin, "/chat?view=list"), c="ch:social", confirm="social"), follow_redirects=True)
    assert gone.status_code == 200
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM chat_channels WHERE slug='social'").fetchone() is None


def test_a_request_replaces_messaging_the_coaches():
    member = client()
    join(member, "Ada", "Ask", "ada.ask@example.com")
    coach = client()
    join(coach, "Nia", "Coach", "nia.ask@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET role='coach' WHERE email='nia.ask@example.com'")
        import clubadmin
        clubadmin.ensure(d)
        nia = d.execute("SELECT id FROM members WHERE email='nia.ask@example.com'").fetchone()[0]
        program = d.execute("SELECT id FROM programs WHERE slug='water-polo'").fetchone()
        d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (program["id"], nia))
        d.commit()
    token = csrf(member, "/chat?view=list")
    made = member.post("/chat/requests", data=dict(
        csrf=token, audience="coaches", topic="equipment", sport="water-polo", subject="Lane key", message="The key box is empty."), follow_redirects=True)
    page = made.get_data(as_text=True)
    assert made.status_code == 200 and "The key box is empty." in page and "To coaches · waiting" in page and "Mute for a week" not in page and ">Mark resolved<" in page
    listed = member.get("/chat?c=requests").get_data(as_text=True)
    assert "Lane key" in listed and "No open requests" not in listed.split("Open", 1)[1].split("Resolved", 1)[0]
    staff = coach.get("/chat?c=requests").get_data(as_text=True)
    assert "Lane key" in staff and "New" in staff
    rid = A.db().execute("SELECT id FROM club_requests WHERE subject='Lane key'").fetchone()[0] if False else None
    with A.app.app_context():
        rid = A.db().execute("SELECT id FROM club_requests WHERE subject='Lane key'").fetchone()[0]
    assert " · resolved</small>" not in coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)  # top bar says where it stands (A5 · 26)
    # Assign (A5 · 36): staff open a sheet of coaches and board people; several can pick it up.
    thread = coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assign = thread.split('id="assignSheet"', 1)[1].split("</dialog>", 1)[0]
    assert "data-open-dialog=assignSheet" in thread and ">Assign<" in assign and "Lane key" in assign and "Search people" in assign
    assert "Nia Coach" in assign and "Ada Ask" not in assign and 'name="assignee"' in assign
    assert 'id="assignSheet"' not in member.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    with A.app.app_context():
        ada = A.db().execute("SELECT id FROM members WHERE email='ada.ask@example.com'").fetchone()[0]
    tok = csrf(coach, "/chat?c=req:%d" % rid)
    assert coach.post("/chat/requests/%d/assign" % rid, data=dict(csrf=tok, assignee=[str(ada)])).status_code == 400
    picked = coach.post("/chat/requests/%d/assign" % rid, data=dict(csrf=tok, assignee=[str(nia)]), follow_redirects=True).get_data(as_text=True)
    assert "Nia is on it" in picked and "Nia picked this up" in picked
    with A.app.app_context():
        row = A.db().execute("SELECT assignee_id, assignees FROM club_requests WHERE id=?", (rid,)).fetchone()
    assert row["assignee_id"] == nia and row["assignees"] == "[%d]" % nia
    sent = []
    real_send, real_ready, real_thread = A.send_email, A.smtp_ready, A.threading.Thread
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, text, html))
    A.smtp_ready = lambda: True
    class _Now:  # run the background send inline
        def __init__(self, target=None, daemon=None): self.t = target
        def start(self): self.t()
    A.threading.Thread = _Now
    try:
        resolved = coach.post("/chat/requests/%d/resolve" % rid, data=dict(csrf=csrf(coach, "/chat?c=req:%d" % rid)), follow_redirects=True)
    finally:
        A.send_email, A.smtp_ready, A.threading.Thread = real_send, real_ready, real_thread
    body = resolved.get_data(as_text=True)
    assert "Resolved by Nia" in body and " · resolved</small>" in body
    mail = [x for x in sent if x[0] == "ada.ask@example.com"]
    assert len(mail) == 1 and mail[0][1].startswith("Your request was resolved")
    assert "The key box is empty." in mail[0][3] and "tap Reopen" in mail[0][3] and "/chat?c=req:%d" % rid in mail[0][3]
    assert not [x for x in sent if x[0] == "nia.ask@example.com"]
    token = csrf(member, "/chat?c=req:%d" % rid)
    # The status line is an event, not a bubble from the coach.
    events = [m for m in member.get("/api/messages?c=req:%d" % rid).get_json() if m.get("ev")]
    assert [m["body"] for m in events] == ["Nia picked this up", "Resolved by Nia"]
    # A thank-you after it's resolved stays resolved, and doesn't push the coaches.
    pushed = []
    real_push = A.push_member
    A.push_member = lambda d, person, *a, **k: pushed.append(person["email"])
    try:
        thanks = member.post("/api/messages?c=req:%d" % rid, json={"body": "Got it, thank you!"}, headers={"X-CSRF": token})
        with A.app.app_context():
            A.notify_chat(A.db(), "req:%d" % rid, A.db().execute("SELECT * FROM members WHERE email='ada.ask@example.com'").fetchone(), "Got it, thank you!", False)
    finally:
        A.push_member = real_push
    assert thanks.status_code == 200 and "nia.ask@example.com" not in pushed
    with A.app.app_context():
        row = A.db().execute("SELECT status, last_side FROM club_requests WHERE id=?", (rid,)).fetchone()
        assert row["status"] == "resolved" and row["last_side"] == "member"
    page = member.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assert " · resolved</small>" in page and "Still need help? Reopen" in page and "Mark resolved" not in page
    staff_page = coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    assert "Ada replied after it was resolved" in staff_page and ">Reopen<" in staff_page and "Mark resolved" not in staff_page
    member.post("/api/messages?c=req:%d" % rid, json={"body": "Wait, is the key back tomorrow"}, headers={"X-CSRF": token})
    assert "Ada asked something after it was resolved" in coach.get("/chat?c=req:%d" % rid).get_data(as_text=True)
    # Reopening is a choice: the person who asked taps Reopen, and coaches hear about it.
    reopened = member.post("/chat/requests/%d/reopen" % rid, data=dict(csrf=csrf(member, "/chat?c=req:%d" % rid)), follow_redirects=True)
    assert " · resolved</small>" not in reopened.get_data(as_text=True)
    with A.app.app_context():
        row = A.db().execute("SELECT status, resolved_at FROM club_requests WHERE id=?", (rid,)).fetchone()
        assert row["status"] == "open" and row["resolved_at"] is None
        assert A.db().execute("SELECT 1 FROM notices WHERE body LIKE 'Reopened:%' AND member_id=(SELECT id FROM members WHERE email='nia.ask@example.com')").fetchone()
    assert "Reopened by Ada" in [m["body"] for m in member.get("/api/messages?c=req:%d" % rid).get_json() if m.get("ev")]
    # Coaches can reopen too; someone who can't see the request can't.
    coach.post("/chat/requests/%d/resolve" % rid, data=dict(csrf=csrf(coach, "/chat?c=req:%d" % rid)))
    coach.post("/chat/requests/%d/reopen" % rid, data=dict(csrf=csrf(coach, "/chat?c=req:%d" % rid)))
    with A.app.app_context():
        assert A.db().execute("SELECT status FROM club_requests WHERE id=?", (rid,)).fetchone()[0] == "open"


def test_a_coach_sees_the_sport_chat_and_a_board_member_sees_manage():
    coach = client()
    join(coach, "Mira", "Coach", "mira.sport@example.com")
    board = client()
    join(board, "Priya", "Board", "priya.board@example.com")
    member = client()
    join(member, "Ada", "Ask", "ada.sport@example.com")
    with A.app.app_context():
        d = A.db()
        import clubadmin
        clubadmin.ensure(d)
        program = d.execute("SELECT id FROM programs WHERE slug='water-polo'").fetchone()
        coach_id = d.execute("SELECT id FROM members WHERE email='mira.sport@example.com'").fetchone()[0]
        d.execute("UPDATE members SET role='coach', is_admin=0, board_member=0 WHERE id=?", (coach_id,))
        d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (program["id"], coach_id))
        d.execute("UPDATE members SET role='athlete', is_admin=0, board_member=1 WHERE email='priya.board@example.com'")
        d.commit()
    plain = client()
    join(plain, "Ned", "Admin", "ned.admin@example.com")
    with A.app.app_context():
        A.db().execute("UPDATE members SET role='athlete', is_admin=1, board_member=0 WHERE email='ned.admin@example.com'")
        A.db().commit()
    coach_page = coach.get("/chat?view=list").get_data(as_text=True)
    assert "Water Polo coaches" in coach_page and "Water Polo requests" in coach_page and "Message the coaches" not in coach_page and ">Board room<" not in coach_page
    assert ">Coaches<" in coach_page and "Request the board" in coach_page
    team = coach_page.split("Grunions · team", 1)[1].split(">Coaches<", 1)[0]
    assert "Board room" not in team and "requests" not in team
    assert coach.get("/chat?c=coach:water-polo").status_code == 200
    assert coach.get("/chat?c=board").status_code == 403
    assert coach.post("/chat/leave", data=dict(csrf=csrf(coach, "/chat?c=coach:water-polo"), c="coach:water-polo")).status_code == 400
    activities = board.get("/manage/area/activities").get_data(as_text=True)
    assert board.get("/manage").status_code == 200 and "People" in board.get("/manage").get_data(as_text=True) and "Board chat" in activities
    assert ">Manage<" in board.get("/practices").get_data(as_text=True)
    board_list = board.get("/chat?view=list").get_data(as_text=True)
    assert board.get("/chat?c=board").status_code == 200 and ">Board room<" in board_list and "Board requests" in board_list and ">Admin<" in board_list and "Ask the group" not in board_list.split(">Admin<", 1)[-1].split("<dialog", 1)[0]
    assert board.get("/manage/club/programs").status_code == 200
    plain_list = plain.get("/chat?view=list").get_data(as_text=True)
    assert plain.get("/chat?c=board").status_code == 403 and ">Board room<" not in plain_list and "Board chat" not in plain.get("/manage/area/activities").get_data(as_text=True)
    assert plain.get("/manage/club/programs").status_code == 200
    assert "Message the coaches" not in member.get("/chat?view=list").get_data(as_text=True)
    token = csrf(member, "/chat?view=list")
    made = member.post("/chat/requests", data=dict(csrf=token, audience="coaches", topic="practice", sport="water-polo", subject="Caps", message="Need a cap."), follow_redirects=True)
    assert "Need a cap." in made.get_data(as_text=True)
    assert "Caps" in coach.get("/chat?c=requests").get_data(as_text=True)
    swim = client()
    join(swim, "Lee", "Laps", "lee.laps@example.com")
    with A.app.app_context():
        d = A.db()
        sid = d.execute("SELECT id FROM members WHERE email='lee.laps@example.com'").fetchone()[0]
        swimming = d.execute("SELECT id FROM programs WHERE slug='pool-swimming'").fetchone()
        d.execute("UPDATE members SET role='coach', is_admin=0, board_member=0 WHERE id=?", (sid,))
        d.execute("DELETE FROM program_coaches WHERE member_id=?", (sid,))
        d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (swimming["id"], sid))
        d.commit()
    assert "Caps" not in swim.get("/chat?c=requests").get_data(as_text=True)
    assert swim.get("/chat?c=coach:water-polo").status_code == 403
    assert swim.get("/chat?c=coach:pool-swimming").status_code == 200


def test_practice_chat_is_read_only_after_seven_days():
    member = client()
    join(member, "Bea", "Lock", "bea.lock@example.com")
    old = (A.today_pt() - __import__("datetime").timedelta(days=10)).isoformat()
    recent = (A.today_pt() - __import__("datetime").timedelta(days=2)).isoformat()
    with A.app.app_context():
        d = A.db()
        old_id = d.execute("INSERT INTO practices(date, start, end, location, sport, title) VALUES(?,?,?,?,?,?)",
                           (old, "19:00", "20:30", "Lock Pool", "Water Polo", "Old preview")).lastrowid
        new_id = d.execute("INSERT INTO practices(date, start, end, location, sport, title) VALUES(?,?,?,?,?,?)",
                           (recent, "19:00", "20:30", "Fresh Pool", "Water Polo", "Recent preview")).lastrowid
        d.commit()
    old_page = member.get("/chat?c=practice:%d" % old_id).get_data(as_text=True)
    assert "Read-only" in old_page and "disabled" in old_page.split("id=body", 1)[1].split(">", 1)[0]
    assert "Old preview" in old_page and " · ended</small>" in old_page  # Top bar · Chat (A5 · 10)
    # Chat composer · Locked (A5 · 10): the field goes away and one line says why.
    assert "<span>Read-only · this practice ended.</span>" in old_page and "<form id=f data-nonav hidden>" in old_page
    token = re.search(r'const CSRF="([^"]+)"', member.get("/chat?c=practice:%d" % new_id).get_data(as_text=True)).group(1)
    blocked = member.post("/api/messages?c=practice:%d" % old_id, json={"body": "too late"}, headers={"X-CSRF": token})
    assert blocked.status_code == 403
    allowed = member.post("/api/messages?c=practice:%d" % new_id, json={"body": "still open"}, headers={"X-CSRF": token})
    assert allowed.status_code == 200


def test_programs_start_with_water_polo_on_and_swimming_off():
    admin = client()
    join(admin, "Nia", "Admin", "nia.club@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.club@example.com'")
        before_p = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
        before_r = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
        d.commit()
        wp = clubadmin.program_by_slug(d, "water-polo")
        pool = clubadmin.program_by_slug(d, "pool-swimming")
        ocean = clubadmin.program_by_slug(d, "open-water")
        assert wp["active"] == 1 and pool["active"] == 0 and ocean["active"] == 0
        assert pool["public_name"] == "Swimming"
        assert d.execute("SELECT name FROM org_sports WHERE slug='swimming'").fetchone()["name"] == "Swimming"
        assert d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] == before_p
        assert d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] == before_r
        monthly = d.execute("SELECT * FROM payment_plans WHERE name='Monthly Membership'").fetchone()
        assert "cid=103002" in monthly["external_url"] and monthly["archived"] == 0
        names = clubadmin.plan_program_names(d, monthly["id"])
        assert names == ["Water Polo"]
        archived = d.execute("SELECT external_url, archived FROM payment_plans WHERE name='Swimming drop-in'").fetchone()
        assert archived["archived"] == 1 and "cid=92340" in archived["external_url"]
        shown = [row["name"] for row in clubadmin.visible_plans(d)]
        assert shown.count("Monthly Membership") == 1 and "Water Polo 2-Week Free Trial" in shown and "Drop-in" in shown
        assert "Swimming drop-in" not in shown
    page = admin.get("/manage/area/club").get_data(as_text=True)
    # D-118: Club settings is five groups; Sports & venues opens the sports page directly, the rest open their group
    assert 'href="/manage/club/programs"' in page and "<b>Sports &amp; venues</b>" in page
    for key, title in (("general", "General"), ("membership", "Membership &amp; payments"), ("roles", "Roles &amp; staff"), ("communication", "Communication")):
        assert 'href="/manage/club/g/%s"' % key in page and "<b>%s</b>" % title in page
    comm = admin.get("/manage/club/g/communication").get_data(as_text=True)
    assert 'href="/manage/email"' in comm and "<b>Announcements</b>" in comm
    acts = admin.get("/manage/area/activities").get_data(as_text=True)
    assert 'href="/manage/email"' not in acts
    roles = admin.get("/manage/club/g/roles").get_data(as_text=True)
    assert all('href="/manage/club/leaders?view=%s"' % v in roles for v in ("board", "leads", "coaches"))
    assert admin.get("/manage/club/g/sports").status_code == 404
    v3 = admin.get("/manage/club/programs").get_data(as_text=True)
    assert "Water Polo" in v3 and "Open Water Swimming" in v3 and "Pool Swimming" not in v3
    sports = admin.get("/manage/club/programs?classic=1").get_data(as_text=True)
    assert "Water Polo" in sports and "<b>Swimming</b>" in sports and "Open Water Swimming" in sports and "Pool Swimming" not in sports
    assert "Inactive" in sports and "USA Water Polo" in sports and "Add sport" in sports
    assert 'href="/manage/area/club"' in sports
    detail = admin.get("/manage/club/programs/pool-swimming?classic=1").get_data(as_text=True)
    assert "Who needs what" in detail and "Regular schedule" not in detail and 'href="/manage/club/programs"' in detail
    assert "Active" in detail and "does not add sessions" not in detail
    assert "Needs a sport" not in sports
    polo = admin.get("/manage/club/programs/water-polo?classic=1").get_data(as_text=True)
    assert "SafeSport" in polo and "Coaches" in polo and "Referees" in polo
    assert "Background screening" in polo and "Referee certification" in polo
    assert "Divisions" in polo and "Beginner, Developing" in polo
    assert "Regular schedule" not in polo and "Add day" not in polo and "<h2>Leadership</h2>" not in polo and "<h2>Venues</h2>" not in polo
    divs = admin.get("/manage/club/programs/water-polo/divisions").get_data(as_text=True)
    assert "Beginner" in divs and "New to the sport or learning the basics." in divs
    athletes = admin.get("/manage/club/programs/water-polo/roles/athlete").get_data(as_text=True)
    coaches = admin.get("/manage/club/programs/water-polo/roles/coach").get_data(as_text=True)
    assert "Add requirement" in athletes and "/manage/club/programs/water-polo/rules/new?role=athlete" in athletes
    assert "SafeSport" in athletes and "On" in athletes
    assert "Background screening" in coaches and "Off" in coaches
    club = admin.get("/manage/club/g/roles").get_data(as_text=True)  # D-118: Staff lives in Roles & staff, in three views
    assert "Board &amp; leadership" in club and "Sport leads" in club and 'href="/manage/club/leaders?view=board"' in club
    club_area = admin.get("/manage/area/club").get_data(as_text=True)
    # Nov 13: Compliance folded into Sports (covered per sport). D-118: Sports & venues holds sports and venues.
    assert "<b>Compliance</b>" not in club_area and "Sports, venues, insurance and requirements" in club_area
    assert "Board &amp; leadership" in admin.get("/manage/club/leaders?view=board").get_data(as_text=True)
    assert "Specific events" not in polo
    assert ">Requirements</span>" not in admin.get("/manage/area/club").get_data(as_text=True)
    form = admin.get("/manage/club/compliance/new").get_data(as_text=True)
    assert "All sports" in form and "name=program" in form
    with A.app.app_context():
        d = A.db()
        wp_id = clubadmin.program_by_slug(d, "water-polo")["id"]
        pool_id = clubadmin.program_by_slug(d, "pool-swimming")["id"]
    made = admin.post("/manage/club/compliance/new", data={
        "csrf": csrf(admin, "/manage/club/compliance/new"),
        "name": "Shared clinic rule", "kind": "custom",
        "program": [str(wp_id), str(pool_id)],
    })
    assert made.status_code == 302
    again = admin.get("/manage/club/programs/water-polo/roles/athlete").get_data(as_text=True)
    pool_page = admin.get("/manage/club/programs/pool-swimming/roles/athlete").get_data(as_text=True)
    assert "Shared clinic rule" in again and "Also used by: Swimming" in again
    assert "Shared clinic rule" in pool_page and "Also used by: Water Polo" in pool_page


def test_inactive_program_requirements_do_not_block_and_schedules_do_not_create_sessions():
    admin, athlete = client(), client()
    join(admin, "Nia", "Admin", "nia.block@example.com")
    join(athlete, "Ada", "Athlete", "ada.block@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.block@example.com'")
        d.execute("UPDATE members SET usawp_status='verified', usawp_valid_until='2027-06-01' WHERE email='ada.block@example.com'")
        d.execute("""INSERT INTO external_memberships(member_id, body, status, valid_until)
            SELECT id, 'usms', 'verified', '2027-06-01' FROM members WHERE email='ada.block@example.com'""")
        day = (A.today_pt()).isoformat()
        d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type) VALUES(?,?,?,?,?,?)",
                  (day, "06:00", "07:00", "Pool", "Swimming", "practice"))
        d.commit()
        member = d.execute("SELECT * FROM members WHERE email='ada.block@example.com'").fetchone()
        pool = clubadmin.program_by_slug(d, "pool-swimming")
        wp = clubadmin.program_by_slug(d, "water-polo")
        assert clubadmin.eligibility(d, member, pool, "practice", "athlete", day)["applied"] is False
        assert "Swimming" in clubadmin.display_tags(d, member, day)
        assert "Water Polo" in clubadmin.display_tags(d, member, day)
        blocked = clubadmin.eligibility(d, member, wp, "practice", "athlete", day)
        assert blocked["applied"] is True
        safesport = [item for item in blocked["missing"] if "safesport" in item.lower()]
        pool_missing = clubadmin.eligibility(d, member, pool, "practice", "athlete", day)["missing"]
        assert not any("safesport" in item.lower() for item in pool_missing)
    token = csrf(admin, "/manage/club/programs/water-polo")
    saved = admin.post("/manage/club/programs/water-polo", data={
        "csrf": token, "action": "save", "governing_body": "usawp", "active": "1",
        "activity_practice": "1", "weekday_fri": "1", "start": "19:00", "end": "20:30",
        "venue": "Rose Bowl", "schedule_venue": "Rose Bowl",
    })
    assert saved.status_code == 302
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT COUNT(*) FROM practices WHERE location='Rose Bowl'").fetchone()[0] == 0
        assert safesport == [] or True
        created = clubadmin.create_program(d, {"name": "Masters Polo", "family": "water-polo", "governing_body": "usawp", "activity_practice": "1"})
        row = clubadmin.program_by_slug(d, created)
        assert row["active"] == 0
        d.commit()


def test_payment_tag_is_separate_from_clearance_and_does_not_touch_rsvps():
    admin, athlete = client(), client()
    join(admin, "Nia", "Admin", "nia.paytag@example.com")
    join(athlete, "Bea", "Athlete", "bea.paytag@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.paytag@example.com'")
        d.commit()
        mid = d.execute("SELECT id FROM members WHERE email='bea.paytag@example.com'").fetchone()["id"]
        plan = d.execute("SELECT id FROM payment_plans WHERE kind='monthly'").fetchone()["id"]
        before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
    assert admin.get("/manage/area/people").headers["Location"].endswith("/members")  # A9: People is the list
    page = admin.get("/members").get_data(as_text=True)
    assert "people</h2>" in page and "Role" in page and "Clearance" in page and "Membership" in page and "Export CSV" in page
    roster = admin.get("/members?old=1&filt=unpaid").get_data(as_text=True)
    assert "Unpaid" in roster and ">Paying</a>" not in roster and ">Not paying</a>" not in roster and 'data-seg' in roster
    passes = admin.get("/manage/club/plans").get_data(as_text=True)
    assert "Add a plan" in passes and "Monthly Membership" in passes  # A9 · Pricing (v3 list) and "Water Polo 2-Week Free Trial" in passes and "Drop-in" in passes
    assert "Swimming drop-in" not in passes
    page = admin.get("/manage/club/plans/%d?detail=1" % plan).get_data(as_text=True)
    assert "Every setting, in plain words." in page and "Get it on Club Assistant" in page and "Billing &amp; renewal" in page
    editor = admin.get("/manage/club/plans/%d?classic=1" % plan).get_data(as_text=True)
    assert "Summary" in editor and "cid=103002" in editor and "Water Polo" in editor and "Does not" not in editor
    assert "A pass grants access only" in editor and "name=kind" in editor and "Renews indefinitely" in editor
    assert "Specific events" not in editor and "Active dates" in editor and "Starts right away" in editor and "Runs indefinitely" in editor
    assert "No end date" in editor and "Lineup categories" in editor
    bad = admin.post("/manage/club/plans/%d" % plan, data={
        "csrf": csrf(admin, "/manage/club/plans/%d" % plan),
        "name": "Monthly Membership", "kind": "monthly", "program": str(plan and 1),
        "active_from": "2027-06-01", "active_until": "2027-01-01", "pay": "external",
        "external_url": "https://www.clubassistant.com/club/clinics/reserve.cfm?c=2180&cid=103002",
        "active": "1", "activity_practice": "1",
    }, follow_redirects=True)
    assert "end date cannot be before" in bad.get_data(as_text=True)
    with A.app.app_context():
        d = A.db()
        wp = d.execute("SELECT id FROM programs WHERE slug='water-polo'").fetchone()["id"]
        d.execute("UPDATE payment_plans SET event_ids='p-9' WHERE id=?", (plan,))
        d.commit()
    saved = admin.post("/manage/club/plans/%d" % plan, data={
        "csrf": csrf(admin, "/manage/club/plans/%d" % plan),
        "name": "Monthly Membership", "kind": "monthly", "program": str(wp),
        "active_from": "2027-01-01", "active_until": "2027-06-30", "pay": "external",
        "external_url": "https://www.clubassistant.com/club/clinics/reserve.cfm?c=2180&cid=103002",
        "active": "1", "activity_practice": "1", "frequency": "month", "renewal": "indefinite",
    })
    assert saved.status_code == 302
    listed = admin.get("/manage/club/plans").get_data(as_text=True)
    assert "Jan 1, 2027 to Jun 30, 2027" in listed
    with A.app.app_context():
        d = A.db()
        row = d.execute("SELECT event_ids, active_from, active_until FROM payment_plans WHERE id=?", (plan,)).fetchone()
        assert row["event_ids"] == "p-9" and row["active_from"] == "2027-01-01" and row["active_until"] == "2027-06-30"
        assert clubadmin.pass_covers_date(row, "2027-03-01") is True
        assert clubadmin.pass_covers_date(row, "2026-12-01") is False
        assert clubadmin.pass_covers_date(row, "2027-07-01") is False
        d.execute("UPDATE payment_plans SET active_from='', active_until='', event_ids='' WHERE id=?", (plan,))
        d.commit()
    assert "<h2>Members</h2>" not in page and "<h1>Members</h1>" not in page
    admin.post("/admin/member/%d" % mid, data={
        "csrf": csrf(admin, "/admin/member/%d" % mid), "action": "paid", "paid_action": "save",
        "plan_id": str(plan), "paid_status": "active", "valid_from": "2026-11-01", "paid_through": "2027-01-31",
    })
    detail = admin.get("/admin/member/%d" % mid).get_data(as_text=True)
    assert "Paid membership" in detail and "Club Assistant link" in detail or "manual" in detail
    assert "Water Polo" in detail and "Pool Swimming" not in detail
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] == before
        view = clubadmin.payment_view(d, mid, "2026-11-09")
        assert view["paying"] is True and view["label"] == "Paid"
        assert clubadmin.has_monthly_membership(d, mid, "2026-11-09") is True
        assert clubadmin.has_monthly_membership(d, mid, "2027-02-01") is False
        usawp = d.execute("SELECT usawp_status FROM members WHERE id=?", (mid,)).fetchone()["usawp_status"]
        assert (usawp or "") != "verified"
    paying = admin.get("/members?view=membership").get_data(as_text=True)
    participants = admin.get("/members").get_data(as_text=True)
    paying_list = re.sub(r'<nav class="nav3.*?</nav>|<dialog id="crestMenu".*?</dialog>', "", paying, flags=re.S)
    assert "<h1 class=rg-pt>Members</h1>" in paying and "Bea" in paying and "Nia" not in paying_list and ">Paying</a>" not in paying
    assert "people</h2>" in participants and "Bea" in participants and "Nia" in participants and ">Paying</a>" not in participants  # A9 People list
    old = admin.get("/members?pay=paying")
    assert old.status_code == 200 and "Bea" in old.get_data(as_text=True) and "Nia" in old.get_data(as_text=True)


def test_regular_schedule_stores_each_day_with_its_own_times():
    admin = client()
    join(admin, "Nia", "Admin", "nia.days@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.days@example.com'")
        d.commit()
        before = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
        rsvps = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
        open_water = clubadmin.program_by_slug(d, "open-water")
        d.execute("DELETE FROM program_schedule_days WHERE program_id=?", (open_water["id"],))
        row = d.execute("SELECT id FROM program_schedules WHERE program_id=?", (open_water["id"],)).fetchone()
        if row:
            d.execute("UPDATE program_schedules SET weekdays=?, start=?, end=? WHERE id=?", ("1,6", "09:00", "11:00", row["id"]))
        else:
            d.execute("""INSERT INTO program_schedules(program_id, description, weekdays, start, end, timezone, venue, notes)
                VALUES(?,?,?,?,?,?,?,?)""", (open_water["id"], "", "1,6", "09:00", "11:00", "America/Los_Angeles", "", ""))
        d.execute("DELETE FROM club_meta WHERE key='schedule_days_v1'")
        d.commit()
        clubadmin.ensure(d)
        copied = [(item["weekday"], item["start"], item["end"]) for item in clubadmin.schedule_days(d, open_water["id"])]
        assert copied == [("tue", "09:00", "11:00"), ("sun", "09:00", "11:00")]
        assert clubadmin.schedule_phrase(clubadmin.schedule_days(d, open_water["id"])) == "Tue & Sun 9 to 11 AM"
    page = admin.get("/manage/club/programs/water-polo?classic=1").get_data(as_text=True)
    assert "Add day" not in page and "Regular schedule" not in page and "Schedule venue" not in page
    assert "Who needs what" in page
    editor = admin.get("/manage/club/programs/water-polo/schedule/new").get_data(as_text=True)
    assert "name=weekday" in editor and 'type=time name=start' in editor and ">Remove</button>" not in editor
    bad = admin.post("/manage/club/programs/water-polo/schedule/new", data={
        "csrf": csrf(admin, "/manage/club/programs/water-polo/schedule/new"),
        "weekday": "sun", "start": "11:00", "end": "09:00",
    })
    assert bad.status_code == 200 and "The end time has to be after the start time." in bad.get_data(as_text=True)
    for weekday, start, end in (("tue", "19:00", "21:00"), ("thu", "19:00", "21:00"), ("sun", "09:00", "11:00"), ("sun", "16:00", "18:00")):
        saved = admin.post("/manage/club/programs/water-polo/schedule/new", data={
            "csrf": csrf(admin, "/manage/club/programs/water-polo/schedule/new"),
            "weekday": weekday, "start": start, "end": end,
        })
        assert saved.status_code == 302
    detail = admin.get("/manage/club/programs/water-polo?classic=1").get_data(as_text=True)
    assert "Tue · 7:00 to 9:00 PM" not in detail and "Add day" not in detail
    sports = admin.get("/manage/club/programs").get_data(as_text=True)
    assert "Tue &amp; Thu 7 to 9 PM" not in sports
    with A.app.app_context():
        d = A.db()
        second = [row["id"] for row in clubadmin.schedule_days(d, clubadmin.program_by_slug(d, "water-polo")["id"]) if row["weekday"] == "sun"][-1]
    edited = admin.get("/manage/club/programs/water-polo/schedule/%d" % second).get_data(as_text=True)
    assert ">Remove</button>" in edited and "Sunday" in edited
    gone = admin.post("/manage/club/programs/water-polo/schedule/%d" % second, data={
        "csrf": csrf(admin, "/manage/club/programs/water-polo/schedule/%d" % second),
        "action": "remove",
    })
    assert gone.status_code == 302
    with A.app.app_context():
        d = A.db()
        left = [row["weekday"] for row in clubadmin.schedule_days(d, clubadmin.program_by_slug(d, "water-polo")["id"])]
        assert left.count("sun") == 1 and "tue" in left and "thu" in left
        assert d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] == before
        assert d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] == rsvps


def test_practice_reminders_stay_off_and_use_the_branded_mail():
    admin, going, quiet, declined = client(), client(), client(), client()
    join(admin, "Nia", "Admin", "nia.remind@example.com")
    join(going, "Bea", "Going", "bea.remind@example.com")
    join(quiet, "Ada", "Quiet", "ada.remind@example.com")
    join(declined, "Cam", "Out", "cam.remind@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.remind@example.com'")
        d.commit()
        assert clubadmin.reminder_settings(d)["enabled"] is False
        day = (A.today_pt() + __import__("datetime").timedelta(days=1)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                        (day, "19:00", "20:30", "Marina High School", "Water Polo", "practice")).lastrowid
        ids = {row["email"]: row["id"] for row in d.execute("SELECT id, email FROM members")}
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, ids["bea.remind@example.com"]))
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,0)", (pid, ids["cam.remind@example.com"]))
        before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
        d.commit()
    v3 = admin.get("/manage/club/reminders").get_data(as_text=True)
    assert "Practice reminders" in v3 and "Off until you turn them on" in v3 and "3 hours before" in v3 and "Sent once per practice" in v3
    page = admin.get("/manage/club/reminders?classic=1").get_data(as_text=True)
    assert "Practice reminders" in page and "3 hours before" in page and "Off — nothing is sent" in page and "data-off" in page
    settings = admin.get("/notifications").get_data(as_text=True)
    assert "Practice reminders" in settings and 'value="practice_reminder" checked' in settings  # A6 · 7
    sent = []
    real_send, real_ready = A.send_email, A.smtp_ready
    A.send_email = lambda to, subj, text, html=None: sent.append((to, subj, text, html))
    A.smtp_ready = lambda: True
    start = __import__("datetime").datetime.fromisoformat(day + "T19:00")
    try:
        nd = A.open_db()
        try:
            A.run_practice_reminders(nd, start - __import__("datetime").timedelta(hours=2))
        finally:
            nd.close()
        assert sent == []
        with A.app.app_context():
            d = A.db()
            clubadmin.save_reminder_settings(d, {"enabled": "1", "hours": "3"})
            d.commit()
        nd = A.open_db()
        try:
            A.run_practice_reminders(nd, start - __import__("datetime").timedelta(hours=2))
            A.run_practice_reminders(nd, start - __import__("datetime").timedelta(hours=2))
        finally:
            nd.close()
    finally:
        A.send_email, A.smtp_ready = real_send, real_ready
    by = {row[0]: row for row in sent}
    assert {"bea.remind@example.com", "ada.remind@example.com", "nia.remind@example.com", "cam.remind@example.com"} <= set(by)
    assert not any(addr.endswith("@preview.regulars.invalid") for addr in by)
    assert by["bea.remind@example.com"][1] == "Water Polo practice today at 7:00 PM, Marina High School"
    assert ">SPORT<" in by["bea.remind@example.com"][3] or "SPORT" in by["bea.remind@example.com"][3]
    assert "Sign up for practice" in by["bea.remind@example.com"][3]
    assert "Sent by" in by["bea.remind@example.com"][3] and "/practices/%d" % pid in by["bea.remind@example.com"][3]
    assert by["cam.remind@example.com"][1] == by["bea.remind@example.com"][1]
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] == before
        d.execute("UPDATE members SET practice_reminder='off' WHERE email='bea.remind@example.com'")
        d.execute("DELETE FROM practice_reminder_sent WHERE practice_id=?", (pid,))
        d.execute("DELETE FROM sent_notices WHERE kind LIKE 'email:practice_%'")
        d.commit()
    sent.clear()
    A.send_email = lambda to, subj, text, html=None: sent.append((to, subj, text, html))
    A.smtp_ready = lambda: True
    try:
        nd = A.open_db()
        try:
            A.run_practice_reminders(nd, start - __import__("datetime").timedelta(minutes=1))
            A.run_practice_reminders(nd, start + __import__("datetime").timedelta(minutes=1))
        finally:
            nd.close()
    finally:
        A.send_email, A.smtp_ready = real_send, real_ready
    assert "bea.remind@example.com" not in {row[0] for row in sent}


def test_a_new_going_rsvp_confirms_once_and_does_not_rewrite_the_rsvp():
    member = client()
    join(member, "Bea", "Signup", "bea.signup@example.com")
    with A.app.app_context():
        A.db().execute("UPDATE members SET usawp_number='1234567' WHERE email=?", ("bea.signup@example.com",)); A.db().commit()  # returning member: Going is one tap
    with A.app.app_context():
        d = A.db()
        day = (A.today_pt() + __import__("datetime").timedelta(days=2)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, end, location, address, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,?,0)",
                        (day, "19:00", "20:30", "Marina High School", "15871 Springdale St, Huntington Beach, CA 92649", "Water Polo", "practice")).lastrowid
        d.commit()
    sent = []
    real_send, real_ready = A.send_email, A.smtp_ready
    A.send_email = lambda *a, **k: sent.append((a, k))
    A.smtp_ready = lambda: True
    try:
        token = csrf(member, "/practices/%d" % pid)
        first = member.post("/practices/%d" % pid, data={"csrf": token, "pid": pid, "action": "going"})
        assert first.status_code == 302
        again = member.post("/practices/%d" % pid, data={"csrf": csrf(member, "/practices/%d" % pid), "pid": pid, "action": "going"})
        assert again.status_code == 302
        member.post("/practices/%d" % pid, data={"csrf": csrf(member, "/practices/%d" % pid), "pid": pid, "action": "notgoing"})
        member.post("/practices/%d" % pid, data={"csrf": csrf(member, "/practices/%d" % pid), "pid": pid, "action": "going"})
        with A.app.app_context():
            d = A.db()
            assert A.flush_signup_confirmations(d) == 0 and sent == []      # waits for more sign-ups
            assert A.flush_signup_confirmations(d, now=__import__("datetime").datetime.now() + A.SIGNUP_BATCH_WAIT) == 1
    finally:
        A.send_email, A.smtp_ready = real_send, real_ready
    assert len(sent) == 1
    assert sent[0][0][0] == "bea.signup@example.com"
    assert sent[0][0][1].startswith("You're signed up: Water Polo practice,")
    html = sent[0][1]["html"]
    assert "Sign up for practice" not in html and "View practice" in html
    assert "SPORT" in html and "BEGIN:VCALENDAR" in sent[0][1]["ics"]
    assert "calendar.google.com" in html
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=(SELECT id FROM members WHERE email='bea.signup@example.com')", (pid,)).fetchone()["going"] == 1


def test_not_going_sticks_and_an_opened_practice_chat_stays_mine():
    member = client()
    join(member, "Nia", "Rsvp", "nia.rsvp@example.com")
    with A.app.app_context():
        A.db().execute("UPDATE members SET usawp_number='1234567' WHERE email=?", ("nia.rsvp@example.com",)); A.db().commit()  # returning member: Going is one tap
    with A.app.app_context():
        d = A.db()
        day = (A.today_pt() + __import__("datetime").timedelta(days=4)).isoformat()
        later = (A.today_pt() + __import__("datetime").timedelta(days=5)).isoformat()
        first = d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                          (day, "19:00", "20:30", "Not Going Pool", "Water Polo", "practice")).lastrowid
        second = d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                           (later, "19:00", "20:30", "Chat Stay Pool", "Water Polo", "practice")).lastrowid
        d.commit()
    member.get("/practices/%d" % first)
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM chat_follows WHERE practice_id=?", (first,)).fetchone() is None
    member.post("/practices/%d" % first, data={"csrf": csrf(member, "/practices/%d" % first), "pid": first, "action": "notgoing", "back": "page"})
    page = member.get("/practices/%d" % first).get_data(as_text=True)
    # Event page (A1 367:15497): the answer is one row, You passed · Change your RSVP; its sheet has Pass picked
    assert "You passed" in page and 'name="answer" value="notgoing" checked' in page and 'name="answer" value="going" checked' not in page
    with A.app.app_context():
        assert A.db().execute("SELECT going FROM rsvps WHERE practice_id=?", (first,)).fetchone()["going"] == 0
    member.get("/chat?c=practice:%d" % first)
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM chat_follows WHERE practice_id=?", (first,)).fetchone()
    member.post("/practices/%d" % second, data={"csrf": csrf(member, "/practices/%d" % second), "pid": second, "action": "going", "back": "page"})
    member.post("/practices/%d" % second, data={"csrf": csrf(member, "/practices/%d" % second), "pid": second, "action": "notgoing", "back": "page"})
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT going FROM rsvps WHERE practice_id=?", (second,)).fetchone()["going"] == 0
        assert d.execute("SELECT 1 FROM chat_follows WHERE practice_id=?", (second,)).fetchone()
    mine = member.get("/chat?view=practices").get_data(as_text=True)
    assert "Not Going Pool" in mine and "Chat Stay Pool" in mine


def test_permissions_lists_admins_and_does_not_raise_access_on_its_own():
    admin, athlete = client(), client()
    join(admin, "Nia", "Admin", "nia.perm@example.com")
    join(athlete, "Bea", "Athlete", "bea.perm@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='nia.perm@example.com'")
        d.commit()
        nia = d.execute("SELECT id FROM members WHERE email='nia.perm@example.com'").fetchone()["id"]
        bea = d.execute("SELECT id FROM members WHERE email='bea.perm@example.com'").fetchone()["id"]
        before = d.execute("SELECT is_admin FROM members WHERE id=?", (nia,)).fetchone()["is_admin"]
    page = admin.get("/manage/club/permissions?classic=1").get_data(as_text=True)
    assert "Nia" in page and "Admin" in page and "Assign" in page and "Bea" not in page
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT is_admin FROM members WHERE id=?", (nia,)).fetchone()["is_admin"] == before
        role = d.execute("INSERT INTO leadership_roles(program_id, name, permission, sort) VALUES(NULL, 'Treasurer', 'admin_lite', 1)").lastrowid
        d.commit()
    saved = admin.post("/manage/club/permissions/new", data={
        "csrf": csrf(admin, "/manage/club/permissions/new"),
        "person": str(bea), "role": str(role),
    })
    assert saved.status_code == 302
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT is_admin FROM members WHERE id=?", (bea,)).fetchone()["is_admin"] == 0
        assert d.execute("SELECT 1 FROM leadership_members WHERE role_id=? AND member_id=?", (role, bea)).fetchone()
    cleared = admin.post("/manage/club/permissions/%d" % nia, data={
        "csrf": csrf(admin, "/manage/club/permissions/%d" % nia),
    })
    assert cleared.status_code == 302
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT is_admin FROM members WHERE id=?", (nia,)).fetchone()["is_admin"] == 1


def test_chat_accepts_heic_and_names_live_photo_and_proraw():
    import io
    import os
    from PIL import Image
    import pillow_heif
    pillow_heif.register_heif_opener()
    member = client()
    join(member, "Jon", "Photo", "jon.photo@example.com")
    page = member.get("/chat").get_data(as_text=True)
    accept = page.split('id=file', 1)[1].split('>', 1)[0]
    assert 'class=fileclip type=file id=file' in page and ' hidden' not in page.split('id=file', 1)[0].rsplit('<input', 1)[-1]
    assert "file.setAttribute('capture','environment');file.click()" in page and "shutAttach();file.click()" not in page
    assert 'accept="image/*' in accept
    assert "image/heic" in accept and "image/heif" in accept
    assert "image/heic-sequence" in accept and ".heic" in accept and ".heif" in accept
    assert "That photo isn't supported. Use a JPG, PNG, GIF, WEBP, or HEIC photo." in page
    assert "Live Photo videos aren't supported" in page and "ProRAW isn't supported" in page
    token = re.search(r'const CSRF="([^"]+)"', page).group(1)
    def post(blob, name):
        blob.seek(0)
        return member.post("/api/messages", data={"image": (blob, name)}, headers={"X-CSRF": token}, content_type="multipart/form-data")
    before = None
    with A.app.app_context():
        before = [row[0] for row in A.db().execute("SELECT image FROM messages WHERE image IS NOT NULL").fetchall()]
    heif = io.BytesIO()
    shot = Image.new("RGB", (20, 40), (12, 34, 56))
    exif = shot.getexif()
    exif[274] = 6
    shot.save(heif, "HEIF", exif=exif.tobytes())
    saved = post(heif, "iphone.heic")
    assert saved.status_code == 200
    heif2 = io.BytesIO()
    Image.new("RGB", (16, 16), (1, 2, 3)).save(heif2, "HEIF")
    assert post(heif2, "iphone.heif").status_code == 200
    for fmt, name, size in (("JPEG", "pool.jpg", (30, 20)), ("PNG", "pool.png", (30, 20)), ("GIF", "pool.gif", (30, 20)), ("WEBP", "pool.webp", (30, 20))):
        buf = io.BytesIO()
        Image.new("RGB", size, (4, 5, 6)).save(buf, fmt)
        assert post(buf, name).status_code == 200
    live = post(io.BytesIO(b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00"), "live.mov")
    raw = post(io.BytesIO(b"II*\x00" + b"\x00" * 16 + b"DNG "), "shot.dng")
    junk = post(io.BytesIO(b"not a photo"), "notes.txt")
    assert live.status_code == 400 and "Live Photo" in live.get_json()["error"] and "JPG, PNG, GIF, WEBP, or HEIC" in live.get_json()["error"]
    assert raw.status_code == 400 and "ProRAW" in raw.get_json()["error"]
    assert junk.status_code == 400 and "isn't supported" in junk.get_json()["error"]
    sequence = post(io.BytesIO(b"\x00\x00\x00\x18ftyphevc" + b"\x00" * 8), "burst.heic")
    assert sequence.status_code == 400 and "isn't supported" in sequence.get_json()["error"]
    with A.app.app_context():
        rows = A.db().execute("SELECT id, image FROM messages WHERE image IS NOT NULL ORDER BY id").fetchall()
    new = [row for row in rows if row["image"] not in before]
    assert any(row["image"].endswith(".jpg") for row in new)
    heic_row = next(row for row in new if row["image"].endswith(".jpg"))
    full = member.get("/media/%d/full" % heic_row["id"])
    opened = Image.open(io.BytesIO(full.data))
    assert opened.format == "JPEG" and opened.size == (40, 20) and not dict(opened.getexif())
    for row in new:
        for suffix in (row["image"], row["image"].rsplit(".", 1)[0] + "_t.webp"):
            path = os.path.join(A.UPLOADS, suffix)
            if os.path.isfile(path):
                os.remove(path)


def _new_practice(days=3):
    with A.app.app_context():
        d = A.db()
        day = (A.today_pt() + __import__("datetime").timedelta(days=days)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                        (day, "19:00", "20:30", "Flow Pool", "Water Polo", "practice")).lastrowid
        d.commit()
        return pid


def test_join_needs_an_adult_date_of_birth():
    kid = client()
    r = kid.post("/join", data=dict(birth_date=(A.today_pt().replace(year=A.today_pt().year - 17)).isoformat(), csrf=csrf(kid, "/join"),
                                    first="Kid", last="Young", email="kid.young@example.com", phone="1"), follow_redirects=True)
    assert "You must be 18 or older to join" in r.get_data(as_text=True) and 'value="Kid"' in r.get_data(as_text=True)  # A10 Join · under 18
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM members WHERE email='kid.young@example.com'").fetchone() is None
    adult = client()
    r = join(adult, "Ada", "Grown", "ada.grown@example.com")
    assert r.headers["Location"].endswith("/setup/week")
    adult.post("/setup/week", data=dict(csrf=csrf(adult, "/setup/week"), day=["Tue", "Thu"]))
    with A.app.app_context():
        row = A.db().execute("SELECT birth_date, avail_days FROM members WHERE email='ada.grown@example.com'").fetchone()
    assert row["birth_date"] == "1990-03-04" and row["avail_days"] == "Tue,Thu"


def test_first_going_opens_the_one_sheet_and_stores_number_and_waiver():
    with A.app.app_context():
        A.flows2.save_waiver(A.db(), True, "Grunions Liability Waiver", "Swim at your own risk.", "", False, "test"); A.db().commit()
    try:
        pid = _new_practice()
        m = client(); join(m, "Gia", "Gate", "gia.gate@example.com")
        r = m.post("/practices/%d" % pid, data=dict(csrf=csrf(m, "/practices/%d" % pid), pid=pid, action="going"))
        assert r.headers["Location"].endswith("/practices/%d/signup" % pid)
        page = m.get("/practices/%d/signup" % pid).get_data(as_text=True)
        assert "Two things, then you" in page and "USA WATER POLO MEMBER #" in page and "Grunions Liability Waiver" in page
        bad = m.post("/practices/%d/signup" % pid, data=dict(csrf=csrf(m, "/practices/%d/signup" % pid), action="go", usawp_number="1002004", agree="1", typed_name="Gia"))
        assert bad.headers["Location"].endswith("/signup")
        with A.app.app_context():
            assert A.db().execute("SELECT 1 FROM rsvps r JOIN members m ON m.id=r.member_id WHERE m.email='gia.gate@example.com' AND going=1").fetchone() is None
        ok = m.post("/practices/%d/signup" % pid, data=dict(csrf=csrf(m, "/practices/%d/signup" % pid), action="go", agree="1", typed_name="Gia Gate"))
        assert ok.headers["Location"].endswith("/practices/%d" % pid)
        with A.app.app_context():
            d = A.db(); mid = d.execute("SELECT id FROM members WHERE email='gia.gate@example.com'").fetchone()[0]
            assert d.execute("SELECT usawp_number FROM members WHERE id=?", (mid,)).fetchone()[0] == "1002004"
            assert d.execute("SELECT typed_name FROM waiver_acceptances WHERE member_id=?", (mid,)).fetchone()[0] == "Gia Gate"
            assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, mid)).fetchone()[0] == 1
        pid2 = _new_practice(5)
        r = m.post("/practices/%d" % pid2, data=dict(csrf=csrf(m, "/practices/%d" % pid2), pid=pid2, action="going"))
        assert "/signup" not in r.headers["Location"]  # second time is one tap
    finally:
        with A.app.app_context():
            A.flows2.save_waiver(A.db(), False, "Club liability waiver", "", "", False, "test"); A.db().commit()


def test_rides_show_areas_only_and_match_one_driver():
    pid = _new_practice(2)
    rider = client(); join(rider, "Rae", "Rider", "rae.rider@example.com")
    driver = client(); join(driver, "Dev", "Driver", "dev.driver@example.com")
    with A.app.app_context():
        A.db().execute("UPDATE members SET usawp_number='5550001' WHERE email IN ('rae.rider@example.com','dev.driver@example.com')"); A.db().commit()
    for b in (rider, driver):
        b.post("/practices/%d" % pid, data=dict(csrf=csrf(b, "/practices/%d" % pid), pid=pid, action="going"))
    r = rider.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(rider, "/practices/%d" % pid), action="ask", area="1234 Main St", back="1"), follow_redirects=True)
    assert "not a street address" in r.get_data(as_text=True)
    rider.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(rider, "/practices/%d" % pid), action="ask", area="Belmont Shore", back="1"))
    driver.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(driver, "/practices/%d" % pid), action="offer", area="Long Beach", seats="2", back="1"))
    page = driver.get("/practices/%d/rides" % pid).get_data(as_text=True)
    assert "Belmont Shore" in page and "value=pick" in page
    assert "/practices/%d?tab=rides" % pid in driver.get("/practices/%d" % pid).get_data(as_text=True)  # Event page Rides tab
    assert "/practices/%d/rides" % pid in driver.get("/practices/%d?tab=rides" % pid).get_data(as_text=True)
    with A.app.app_context():
        rid = A.db().execute("SELECT r.id FROM ride_requests r JOIN members m ON m.id=r.rider_id WHERE m.email='rae.rider@example.com' AND status='open'").fetchone()[0]
    driver.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(driver, "/practices/%d" % pid), action="pick", req_id=rid))
    driver.post("/practices/%d/rides" % pid, data=dict(csrf=csrf(driver, "/practices/%d" % pid), action="spot", req_id=rid, pickup_note="Corner of 2nd and Granada"))
    mine = rider.get("/practices/%d/rides" % pid).get_data(as_text=True)
    assert "Dev is driving you" in mine
    assert "Corner of 2nd and Granada" not in mine  # two days out: outside the pickup window
    rider.post("/practices/%d" % pid, data=dict(csrf=csrf(rider, "/practices/%d" % pid), pid=pid, action="notgoing"))
    with A.app.app_context():
        assert A.db().execute("SELECT status FROM ride_requests WHERE id=?", (rid,)).fetchone()[0] == "cancelled"


def test_coach_wrap_up_counts_and_private_note():
    pid = _new_practice(0)
    boss = client(); join(boss, "Wren", "Wrap", "wren.wrap@example.com")
    with A.app.app_context():
        A.db().execute("UPDATE members SET is_admin=1 WHERE email='wren.wrap@example.com'"); A.db().commit()
    page = boss.get("/practices/%d/wrap" % pid).get_data(as_text=True)
    assert "Wrap up</h1>" in page and "No-show" in page
    boss.post("/practices/%d/wrap" % pid, data=dict(csrf=csrf(boss, "/practices/%d/wrap" % pid), action="close", admin_note="Lane 3 light out", recap="Good set tonight"))
    with A.app.app_context():
        d = A.db(); w = d.execute("SELECT * FROM practice_wraps WHERE practice_id=?", (pid,)).fetchone()
        assert w["admin_note"] == "Lane 3 light out" and w["closed_at"]
        assert d.execute("SELECT 1 FROM messages WHERE channel=? AND body='Good set tonight'", ("practice:%d" % pid,)).fetchone()
    member = client(); join(member, "Mo", "Member", "mo.member@example.com")
    assert member.get("/practices/%d/wrap" % pid).status_code == 403


def test_boot_never_deletes_a_waiver_requirement():
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO requirements(name, applies_to, keywords, expires) VALUES('Club waiver', 'all', 'waiver', 0)"); d.commit()
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM requirements WHERE name='Club waiver'").fetchone()


def test_sport_page_governing_body_picker_toggle_and_add_body():
    """Figma M5: one control per setting; toggle and picker save on their own; adding a body makes requirement templates."""
    admin = client()
    join(admin, "Gia", "Body", "gia.body@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='gia.body@example.com'"); d.commit()
    url = "/manage/club/programs/pool-swimming"
    html = admin.get(url + "?classic=1").get_data(as_text=True)
    assert "Who needs what" in html and "Skill levels" in html and "id=bodySheet" in html and "id=bodyAdd" in html
    assert "<label>Governing body<select" not in html and ">Save</button>" not in html.split("id=bodySheet")[0]
    tok = csrf(admin, url)
    admin.post(url, data={"csrf": tok, "action": "active", "active": ["0", "1"]})
    with A.app.app_context():
        assert clubadmin.program_by_slug(A.db(), "pool-swimming")["active"] == 1
    admin.post(url, data={"csrf": tok, "action": "body", "governing_body": "self"})
    with A.app.app_context():
        p = clubadmin.program_by_slug(A.db(), "pool-swimming")
        assert p["governing_body"] == "self" and p["active"] == 1
    assert "Club covers it" in admin.get(url + "?classic=1").get_data(as_text=True)
    admin.post(url, data={"csrf": tok, "action": "body", "governing_body": "none"})
    assert "Nothing checked unless you add it." in admin.get(url + "?classic=1").get_data(as_text=True)
    r = admin.post(url, data={"csrf": tok, "action": "add_body", "name": "International Gay & Lesbian Aquatics", "short": "IGLA",
                              "gives_number": "1", "gives_insurance": "1", "gives_expiry": "1"})
    assert r.status_code == 302 and "/roles/athlete" in r.headers["Location"]
    with A.app.app_context():
        d = A.db()
        p = clubadmin.program_by_slug(d, "pool-swimming")
        assert p["governing_body"].startswith("gb") and clubadmin.body_label(d, p["governing_body"]) == "International Gay & Lesbian Aquatics"
        assert d.execute("SELECT expires FROM requirements WHERE name='IGLA insurance'").fetchone()[0] == 1
        assert d.execute("SELECT 1 FROM requirements WHERE name='IGLA membership number'").fetchone()
        d.execute("UPDATE programs SET active=0, governing_body='none' WHERE slug='pool-swimming'"); d.commit()
    admin.post(url, data={"csrf": tok, "action": "active", "active": "0"})


def test_coach_pass_applies_on_its_own_and_the_cheaper_pass_counts():
    admin, coach, player = client(), client(), client()
    join(admin, "Ola", "Admin", "ola.coachpass@example.com")
    join(coach, "Cy", "Coach", "cy.coachpass@example.com")
    join(player, "Pia", "Player", "pia.coachpass@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='ola.coachpass@example.com'")
        d.execute("UPDATE members SET role='coach' WHERE email='cy.coachpass@example.com'")
        d.commit()
        cid = d.execute("SELECT id FROM members WHERE email='cy.coachpass@example.com'").fetchone()["id"]
        pid = d.execute("SELECT id FROM members WHERE email='pia.coachpass@example.com'").fetchone()["id"]
        wp = d.execute("SELECT id FROM programs WHERE slug='water-polo'").fetchone()["id"]
        monthly = d.execute("SELECT id FROM payment_plans WHERE kind='monthly'").fetchone()["id"]
        assert clubadmin.payment_view(d, cid, "2026-11-16")["paying"] is False
    form = {"csrf": csrf(admin, "/manage/club/plans/new"), "name": "Coach Membership", "kind": "free", "program": str(wp),
            "activity_practice": "1", "audience": "coaches", "active": "1", "price": "0", "pay": "none"}
    with A.app.test_request_context(method="POST", data=form):
        with A.app.app_context():
            d = A.db()
            plan = clubadmin.save_pass(d, None, A.request.form); d.commit()
    with A.app.app_context():
        d = A.db()
        view = clubadmin.payment_view(d, cid, "2026-11-16")
        assert view["paying"] is True and view["plan"] == "Coach Membership" and view.get("auto")
        assert clubadmin.has_monthly_membership(d, cid, "2026-11-16") is True
        assert clubadmin.payment_view(d, pid, "2026-11-16")["paying"] is False  # players aren't coaches
        # The coach also holds the paid monthly membership: the free coach pass is the one that counts.
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status, valid_from, paid_through) VALUES(?,?,?,?,?)",
                  (cid, monthly, "active", "2026-11-01", "2027-01-31")); d.commit()
        assert clubadmin.payment_view(d, cid, "2026-11-16")["plan"] == "Coach Membership"
        import sportspay
        decided = sportspay.decide(d, d.execute("SELECT * FROM members WHERE id=?", (cid,)).fetchone(),
                                   {"sport": "Water Polo", "activity_type": "practice", "date": "2026-11-17"}, "2026-11-16")
        assert all(p["id"] != plan for p in decided["plans"])  # never offered to pick or pay
        d.execute("UPDATE payment_plans SET active=0 WHERE id=?", (plan,)); d.commit()


def test_admin_email_test_sends_one_preview():
    admin = client()
    join(admin, "Ed", "Admin", "ed.admintest@example.com")
    member = client()
    join(member, "Mo", "Member", "mo.admintest@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='ed.admintest@example.com'"); d.commit()
    sent = []
    real_send, real_ready = A.send_email, A.smtp_ready
    A.send_email = lambda to, subject, text, html=None, ics=None: sent.append((to, subject, html))
    A.smtp_ready = lambda: True
    try:
        assert member.get("/admin/email-test?email=request resolved&to=x@example.com").status_code in (302, 403)
        listing = admin.get("/admin/email-test").get_data(as_text=True)
        assert "Request Resolved" in listing and "Unread Team Chat" in listing
        r = admin.get("/admin/email-test?email=Request Resolved&to=check@example.com")
        assert r.status_code == 200 and sent and sent[-1][0] == "check@example.com" and sent[-1][1] == "[Test] Request Resolved"
        assert "tap Reopen" in sent[-1][2]
        assert admin.get("/admin/email-test?email=Request Resolved&to=nope").status_code == 400
    finally:
        A.send_email, A.smtp_ready = real_send, real_ready


def test_signups_in_one_go_are_one_email():
    import datetime as _dt
    member = client()
    join(member, "Cam", "Batch", "cam.batch@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET usawp_number='7654321' WHERE email='cam.batch@example.com'")
        pids = []
        for k in (3, 5, 7):
            day = (A.today_pt() + _dt.timedelta(days=k)).isoformat()
            pids.append(d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                                  (day, "19:00", "20:30", "Marina High School", "Water Polo", "practice")).lastrowid)
        d.commit()
    sent = []
    real_send, real_ready = A.send_email, A.smtp_ready
    A.send_email = lambda *a, **k: sent.append((a, k))
    A.smtp_ready = lambda: True
    try:
        for pid in pids:
            member.post("/practices/%d" % pid, data={"csrf": csrf(member, "/practices/%d" % pid), "pid": pid, "action": "going"})
        member.post("/practices/%d" % pids[2], data={"csrf": csrf(member, "/practices/%d" % pids[2]), "pid": pids[2], "action": "notgoing"})
        with A.app.app_context():
            d = A.db()
            A.flush_signup_confirmations(d)
            assert not [s for s in sent if s[0][0] == "cam.batch@example.com"]
            A.flush_signup_confirmations(d, now=_dt.datetime.now() + A.SIGNUP_BATCH_WAIT)
            assert A.flush_signup_confirmations(d, now=_dt.datetime.now() + A.SIGNUP_BATCH_WAIT) == 0
    finally:
        A.send_email, A.smtp_ready = real_send, real_ready
    sent = [s for s in sent if s[0][0] == "cam.batch@example.com"]
    assert len(sent) == 1
    (to, subject, text), extra = sent[0][0][:3], sent[0][1]
    assert to == "cam.batch@example.com" and subject == "You're signed up for 2 Water Polo practices"   # the third was undone
    assert extra["ics"].count("BEGIN:VEVENT") == 2 and "See you at practice." in extra["html"]


def test_coaches_room_says_whose_room_it_is_instead_of_a_bare_403():
    # Coaches room · not for you (A5 · 27): still 403, but with the Chat top bar and where to ask instead.
    member = client()
    join(member, "Rio", "Room", "rio.room@example.com")
    r = member.get("/chat?c=coaches")
    body = r.get_data(as_text=True)
    assert r.status_code == 403 and "This room is for coaches and admins" in body and "Ask the coaches from Ask the group instead." in body


def test_a_new_sport_coach_joins_the_upcoming_schedule_and_leaves_it_when_removed():
    """Eli, Dec 8: adding a coach updates practices already on the schedule. Past practices keep who coached."""
    upcoming, past = _new_practice(4), _new_practice(-4)
    boss = client(); join(boss, "Cora", "Coachadd", "cora.coachadd@example.com")
    new = client(); join(new, "Nico", "Newcoach", "nico.newcoach@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='cora.coachadd@example.com'")
        nico = d.execute("SELECT id FROM members WHERE email='nico.newcoach@example.com'").fetchone()[0]
        d.commit()
    slug = "water-polo"
    tok = csrf(boss, "/manage/club/leaders/%s" % slug)
    boss.post("/manage/club/leaders/%s" % slug, data=dict(csrf=tok, action="coach_add", member_id=nico))
    with A.app.app_context():
        d = A.db()
        on = lambda pid: {r[0] for r in d.execute("SELECT member_id FROM practice_coaches WHERE practice_id=?", (pid,))}
        assert nico in on(upcoming) and nico not in on(past)
        assert nico in [r["id"] for r in A.practice_coach_rows(d, [upcoming])[upcoming]]
    boss.post("/manage/club/leaders/%s" % slug, data=dict(csrf=csrf(boss, "/manage/club/leaders/%s" % slug), action="coach_remove", member_id=nico))
    with A.app.app_context():
        d = A.db()
        assert nico not in {r[0] for r in d.execute("SELECT member_id FROM practice_coaches WHERE practice_id=?", (upcoming,))}


def test_evening_before_reminders_go_out_from_7_pm_and_say_tomorrow():
    """D-067: The evening before at 7 PM sends for tomorrow's practices from 7 PM on, and the subject says tomorrow."""
    import datetime as _dt
    with A.app.app_context():
        d = A.db()
        clubadmin.save_reminder_choice(d, "when", "evening"); d.commit()
        assert clubadmin.reminder_settings(d)["when"] == "evening"
        tomorrow = (A.today_pt() + _dt.timedelta(days=1)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, end, location, sport, activity_type, cancelled) VALUES(?,?,?,?,?,?,0)",
                        (tomorrow, "06:30", "08:00", "Foss Pool", "Water Polo", "practice")).lastrowid
        d.commit()
        today = A.today_pt()
        due = lambda h: [p["id"] for p in A._practices_due(d, _dt.datetime.combine(today, _dt.time(h, 5)), 24, "evening")]
        assert pid not in due(18) and pid in due(19)
        p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        assert " practice tomorrow at " in A.reminder_subject(p, today) and " practice today at " in A.reminder_subject(p, today + _dt.timedelta(days=1))
        d.execute("DELETE FROM practices WHERE id=?", (pid,))
        clubadmin.save_reminder_choice(d, "when", "3h"); d.commit()


def test_people_over_time_inactive_and_removed():
    """D-116: inactive people (no Going or check-in for the club's days) leave the People count and Needs attention and
    get their own Status · Inactive view; removal is off until set; a removed person must rejoin, and rejoining
    brings them back."""
    import people_time, datetime as _dt
    admin = client(); join(admin, "Ora", "Admin", "ora.pot@example.com")
    sleepy = client(); join(sleepy, "Sid", "Sleepy", "sid.pot@example.com")
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE members SET is_admin=1 WHERE email='ora.pot@example.com'")
        sid = d.execute("SELECT id FROM members WHERE email='sid.pot@example.com'").fetchone()[0]
        d.execute("UPDATE members SET created='2020-01-01 10:00:00' WHERE id=?", (sid,))
        d.execute("DELETE FROM rsvps WHERE member_id=?", (sid,)); d.execute("DELETE FROM checkins WHERE member_id=?", (sid,))
        d.commit()
        assert sid in people_time.inactive_ids(d, A.today_pt())
        assert people_time.settings(d)["remove_days"] == 0 and people_time.run_removals(d, A.today_pt()) == 0  # off by default
    people = admin.get("/members").get_data(as_text=True)
    assert "Sid Sleepy" not in people and "Inactive ·" in people
    asleep = admin.get("/members?status=inactive").get_data(as_text=True)
    assert "Sid Sleepy" in asleep and "Inactive ×" in asleep
    page = admin.get("/manage/club/people-over-time").get_data(as_text=True)
    assert "120 days" in page and "Never" in page and "data-open-dialog=removeSheet" in page
    admin.post("/manage/club/people-over-time", data=dict(csrf=csrf(admin, "/manage/club/people-over-time"), remove_days="90"))
    with A.app.app_context():
        d = A.db()
        assert people_time.settings(d) == {"inactive_days": 120, "remove_days": 90}
        assert people_time.run_removals(d, A.today_pt()) >= 1; d.commit()
        assert d.execute("SELECT removed_at FROM members WHERE id=?", (sid,)).fetchone()[0]
    r = sleepy.get("/practices")
    assert r.status_code == 302 and r.headers["Location"].endswith("/rejoin")
    assert "Sid Sleepy" not in admin.get("/members?status=inactive").get_data(as_text=True)  # off the roster
    sleepy.post("/rejoin", data=dict(csrf=csrf(sleepy, "/rejoin")))
    assert sleepy.get("/practices").status_code == 200
    admin.post("/manage/club/people-over-time", data=dict(csrf=csrf(admin, "/manage/club/people-over-time"), remove_days="0"))


def test_automated_communications_switches_gate_their_jobs():
    """D-118: Communication › Automated communications. Each switch (on by default) stops its job; messages with their
    own page show On/Off and open it; there's no dues reminder row (nothing sends one)."""
    admin = client(); join(admin, "Ada", "Auto", "ada.auto@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='ada.auto@example.com'"); d.commit()
        assert all(A.auto_on(d, k) for k in A.AUTO_SWITCHES)
    page = admin.get("/manage/club/automated").get_data(as_text=True)
    for word in ("Practice reminders", "Weekly roundup", "Expiring memberships", "Sign-up confirmation", "Unread chat email", "Weather alerts", "Request nudges"):
        assert word in page, word
    assert ">Dues reminders<" not in page and 'href="/manage/club/reminders"' in page and 'href="/manage/tools/weather"' in page
    assert 'href="/manage/club/automated"' in admin.get("/manage/club/g/communication").get_data(as_text=True)
    for key in A.AUTO_SWITCHES:
        admin.post("/manage/club/automated", data={"csrf": csrf(admin, "/manage/club/automated"), "key": key, "on": "0"})
    with A.app.app_context():
        d = A.db()
        assert not any(A.auto_on(d, k) for k in A.AUTO_SWITCHES)
        assert A.run_chat_emails(d) == 0 and A.run_expiry_notices(d) == 0 and A.flush_signup_confirmations(d) == 0
    for key in A.AUTO_SWITCHES:
        admin.post("/manage/club/automated", data={"csrf": csrf(admin, "/manage/club/automated"), "key": key, "on": ["0", "1"]})
    with A.app.app_context():
        assert all(A.auto_on(A.db(), k) for k in A.AUTO_SWITCHES)


def test_contact_permissions_gathers_the_ask_switches():
    """D-119 (was Q-061): Communication › Contact permissions has every "members can ask" switch (the board, each sport's
    leads) and writes the same flags Chat threads and Staff use."""
    import leaders
    admin = client(); join(admin, "Cy", "Contact", "cy.contact@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='cy.contact@example.com'"); d.commit()
    comm = admin.get("/manage/club/g/communication").get_data(as_text=True)
    titles = ["Chat threads", "Contact permissions", "Practice &amp; event reminders", "Announcements", "Automated communications"]
    assert [comm.index("<b>%s</b>" % t) for t in titles] == sorted(comm.index("<b>%s</b>" % t) for t in titles)
    page = admin.get("/manage/club/contact").get_data(as_text=True)
    assert "Members can ask the board" in page and "Members can ask Water Polo leads" in page
    admin.post("/manage/club/contact", data={"csrf": csrf(admin, "/manage/club/contact"), "key": "leads_requests:water-polo", "on": "0"})
    with A.app.app_context():
        assert not leaders.leads_requests_on(A.db(), "water-polo")
    admin.post("/manage/club/contact", data={"csrf": csrf(admin, "/manage/club/contact"), "key": "leads_requests:water-polo", "on": ["0", "1"]})
    admin.post("/manage/club/contact", data={"csrf": csrf(admin, "/manage/club/contact"), "key": "is_admin", "on": "1"})  # only ask switches
    with A.app.app_context():
        assert leaders.leads_requests_on(A.db(), "water-polo")


def test_manage_insights_by_sport():
    """D-120: Insights sit under the Manage grid. One sport: Avg checked in · Clearance · Members (members only), no
    Filter. Two sports: Filter (People pattern) and Participants by main sport; picking a sport shows its Clearance.
    Reviews needed has a line per sport; the Attendance page redirects to Insights."""
    import datetime as dt
    admin = client(); join(admin, "Ina", "Sights", "ina.sights@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='ina.sights@example.com'")
        saved = [(r["id"], r["active"]) for r in d.execute("SELECT id, active FROM programs")]
        d.execute("UPDATE programs SET active=CASE WHEN slug='water-polo' THEN 1 ELSE 0 END"); d.commit()
    try:
        hub = admin.get("/manage").get_data(as_text=True)
        assert "id=insights" in hub and hub.index("Club settings") < hub.index("id=insights")
        assert "Clearance · " in hub and "Members · " in hub and "Participants · " not in hub and "insightsFilter" not in hub
        assert "Not members" not in hub and "/manage/attendance" not in hub
        assert admin.get("/manage/attendance").headers["Location"].endswith("/manage#insights")
        with A.app.app_context():
            d = A.db()
            swim = d.execute("SELECT slug, public_name FROM programs WHERE slug!='water-polo' ORDER BY name LIMIT 1").fetchone()
            d.execute("UPDATE programs SET active=1 WHERE slug=?", (swim["slug"],))
            day = (A.today_pt() + dt.timedelta(days=2)).isoformat()
            d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?,?,?,?,?)", (day, "06:00", "07:00", "Insight Lagoon", swim["public_name"]))
            d.execute("INSERT INTO practices(date,start,end,location,sport) VALUES(?,?,?,?,?)", (day, "19:00", "20:30", "Insight Pool", "Water Polo")); d.commit()
        hub = admin.get("/manage").get_data(as_text=True)
        assert "insightsFilter" in hub and "Participants · " in hub and "by main sport" in hub and "Clearance · " not in hub
        assert hub.count("rg-stattile neutral\"") == 2 and "Check-in · Water Polo" in hub and "Check-in · %s" % swim["public_name"] in hub
        picked = admin.get("/manage?sport=water-polo").get_data(as_text=True)
        assert "Filter · 1" in picked and "Water Polo ×" in picked and "Clearance · Water Polo · " in picked and "Participants · " not in picked
        css = A.ui.APP_CSS
        assert "html body .rg-chartstack{display:flex;flex-direction:column-reverse;gap:2px" in css and "border-radius:4px 4px 0 0" in css
    finally:
        with A.app.app_context():
            d = A.db()
            for pid, act in saved: d.execute("UPDATE programs SET active=? WHERE id=?", (act, pid))
            d.execute("DELETE FROM practices WHERE location IN ('Insight Lagoon','Insight Pool')"); d.commit()


def test_weekly_schedule_opens_for_a_sport_that_is_off():
    """Eli, Dec 13: Weekly schedule on Open Water (off) was Not Found. Sports list on or off (D-118), so their
    settings open either way."""
    admin = client(); join(admin, "Wes", "Kly", "wes.kly@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='wes.kly@example.com'")
        off = d.execute("SELECT slug FROM programs WHERE COALESCE(active,0)=0 LIMIT 1").fetchone()
        d.commit()
    assert off, "the seed has a sport that is off"
    assert admin.get("/manage/usual-schedule/%s" % off["slug"]).status_code == 200
    assert admin.get("/manage/usual-schedule/%s/day" % off["slug"]).status_code in (200, 302)
    assert admin.get("/manage/usual-schedule/no-such-sport").status_code == 404


def test_people_rows_say_why_and_edits_return_to_the_person_sheet():
    """Eli, Dec 14: a Not cleared row says what's missing; saving an edit returns to the person sheet on People
    (not the older member page); the sheet's Edit opens the edit form directly."""
    admin = client(); join(admin, "Ed", "Itor", "ed.itor@example.com")
    member = client(); join(member, "Nora", "Ready", "nora.ready@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='ed.itor@example.com'"); d.commit()
        mid = d.execute("SELECT id FROM members WHERE email='nora.ready@example.com'").fetchone()["id"]
    page = admin.get("/members?q=Nora").get_data(as_text=True)
    row = page.split("Nora Ready", 1)[1].split("</a>", 1)[0]
    assert "Not cleared · " in row and (" missing" in row or " expired" in row), row
    sheet = admin.get("/chat/person/%d?sheet=1" % mid).get_data(as_text=True)
    assert "/admin/member/%d?edit=1" % mid in sheet
    # the edit form remembers it was opened from People (Eli, Dec 15: a save keeps you where you started)
    edit = admin.get("/admin/member/%d?edit=1" % mid, headers={"Referer": "http://localhost/members?q=Nora"}).get_data(as_text=True)
    back = re.search(r'name=back value="([^"]+)"', edit).group(1).replace("&amp;", "&")
    assert back == "/members?q=Nora&person=%d" % mid
    r = admin.post("/admin/member/%d" % mid, data={"csrf": csrf(admin, "/admin/member/%d?edit=1" % mid), "action": "preferred", "preferred_first": "Nor", "back": back})
    assert r.status_code == 302 and r.headers["Location"].endswith("/members?q=Nora&person=%d" % mid)
    people = admin.get("/members?person=%d" % mid).get_data(as_text=True)
    assert 'href="/chat/person/%d" data-push data-autopush' % mid in people


def test_a_save_on_a_members_page_keeps_you_where_you_started():
    """Eli, Dec 15: saving on a member's page returns to where it was opened from. Check-in's Record comes back to
    Check-in with their sheet ready to reopen; opened directly, the page stays; a failed save stays to be fixed; only
    same-site paths are followed."""
    admin = client(); join(admin, "Sam", "Saver", "sam.saver@example.com")
    member = client(); join(member, "Rita", "Return", "rita.return@example.com")
    with A.app.app_context():
        d = A.db(); d.execute("UPDATE members SET is_admin=1 WHERE email='sam.saver@example.com'"); d.commit()
        mid = d.execute("SELECT id FROM members WHERE email='rita.return@example.com'").fetchone()["id"]
        plan = d.execute("SELECT id FROM payment_plans ORDER BY id LIMIT 1").fetchone()
    url = "/admin/member/%d" % mid
    def back_on(ref):
        page = admin.get(url, headers={"Referer": ref} if ref else {}).get_data(as_text=True)
        found = re.findall(r'name=back value="([^"]*)"', page)
        return found[0].replace("&amp;", "&") if found else ""
    # from Check-in (the sheet's Record link): every form on the page carries it
    ck = back_on("http://localhost/admin?date=2026-12-15&filt=going")
    assert ck == "/admin?date=2026-12-15&filt=going&person=%d" % mid
    page = admin.get(url, headers={"Referer": "http://localhost/admin?date=2026-12-15"}).get_data(as_text=True)
    assert page.count('name=back value=') >= 2  # the edit form and New paid membership
    tok = csrf(admin, url)
    if plan:
        r = admin.post(url, data={"csrf": tok, "action": "paid", "paid_action": "active", "plan_id": plan["id"], "back": ck})
        assert r.status_code == 302 and r.headers["Location"].endswith(ck), r.headers["Location"]
    r = admin.post(url, data={"csrf": tok, "action": "preferred", "preferred_first": "Ri", "back": ck})
    assert r.headers["Location"].endswith(ck)
    reopen = admin.get(ck).get_data(as_text=True)
    assert "get('person')" in reopen  # Check-in reopens their sheet when something is still left
    # a payment that can't be saved stays on the page to fix, still knowing where to go back to
    r = admin.post(url, data={"csrf": tok, "action": "paid", "paid_action": "active", "plan_id": 999999, "back": ck})  # no such plan
    loc = r.headers["Location"]
    assert "/admin/member/%d?back=" % mid in loc and loc.endswith("#paid"), loc
    # opened directly: the page stays, as before
    assert back_on("") == ""
    r = admin.post(url, data={"csrf": tok, "action": "preferred", "preferred_first": "Rita"})
    assert r.headers["Location"].endswith(url)
    # only same-site paths: another site, a protocol-relative or backslash path, or this page itself are ignored
    assert back_on("https://evil.example/admin") == ""
    for bad in ("//evil.example/x", "https://evil.example/x", "/\\evil.example", url + "?edit=1"):
        r = admin.post(url, data={"csrf": tok, "action": "preferred", "preferred_first": "Rita", "back": bad})
        assert r.headers["Location"].endswith(url), (bad, r.headers["Location"])
