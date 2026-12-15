"""Custom channels (ch:<slug>) are for the people in them (Who's in: everyone, by sport, by role, or picked people).
Someone outside a channel can't read it on any path: the page, the messages API, reactions, photos, polls, info,
mute / pin / read / leave, the Chat and Channels lists, unread counts, pushes and chat emails. Admins still read
every channel (they edit and delete them). Old ask: rooms show a member only their own notes."""
import datetime as dt
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "chanadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A

SENT = []
A.send_email = lambda to, subject, text, html=None, ics=None: SENT.append((to, subject, text))
A.smtp_ready = lambda: True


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


def _channel(c, title, **rules):
    data = {"csrf": _csrf(c, "/chat/channels"), "title": title, "audience": "everyone", "who_posts": "everyone", "can_leave": "1"}
    data.update(rules)
    r = c.post("/chat/channels", data=data)
    assert r.status_code == 302, r.status_code
    return "ch:" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _say(c, ch, body):
    r = c.post("/api/messages?c=" + ch, json={"body": body}, headers={"X-CSRF": _csrf(c)})
    assert r.status_code == 200, r.status_code
    with A.app.app_context():
        return A.db().execute("SELECT MAX(id) FROM messages WHERE channel=?", (ch,)).fetchone()[0]


ADMIN = _member("Ada", "athlete", admin=1)
COACH = _member("Cole", "coach")
COACH2 = _member("Cara", "coach")
ANA = _member("Ana")
BEN = _member("Ben")


def _seen_from(ch, *people):
    """These people have a read mark at the start of the chat, as anyone who once opened it does."""
    with A.app.app_context():
        for mid in people:
            A.db().execute("INSERT OR REPLACE INTO chat_reads(member_id, channel, last_read) VALUES(?,?,0)", (mid, ch))
        A.db().commit()


def _refused(c, ch, mid, pid=None):
    """Every way into one channel or one of its messages is closed to this person."""
    with A.app.app_context():
        A.db().execute("UPDATE messages SET image='nope.webp' WHERE id=?", (mid,)); A.db().commit()  # a photo message
    token = _csrf(c)
    assert c.get("/chat?c=" + ch).status_code == 403
    assert c.get("/api/messages?c=" + ch).status_code == 403
    assert c.get("/api/messages?c=%s&sync=1" % ch).status_code == 403
    assert c.post("/api/messages?c=" + ch, json={"body": "let me in"}, headers={"X-CSRF": token}).status_code == 403
    assert c.get("/api/reactions?c=" + ch).status_code == 403
    assert c.get("/chat/info?c=" + ch).status_code == 403
    for path, extra in (("/chat/mute", {"mute": "off"}), ("/chat/pin", {}), ("/chat/read", {}), ("/chat/leave", {})):
        assert c.post(path, data=dict(csrf=token, c=ch, **extra)).status_code == 403, path
    assert c.post("/api/messages/%d/react" % mid, json={"emoji": "👍"}, headers={"X-CSRF": token}).status_code == 403
    assert c.get("/api/messages/%d/reactors" % mid).status_code == 403
    assert c.post("/api/messages/%d" % mid, json={"body": "edited"}, headers={"X-CSRF": token}).status_code == 403
    assert c.delete("/api/messages/%d" % mid, headers={"X-CSRF": token}).status_code == 403
    assert c.get("/media/%d/full" % mid).status_code == 403
    assert c.get("/polls/new?c=" + ch).status_code == 404
    assert c.get("/chat/polls?c=" + ch).status_code == 404
    assert c.get("/api/polls/sticky?c=" + ch).get_json()["html"] == ""
    if pid:
        assert c.get("/polls/%d" % pid).status_code == 404
        assert c.get("/api/polls/%d/draft?c=%s" % (pid, ch)).status_code == 404


def _listed(c, ch):
    slug = ch.split(":", 1)[1]
    return ('c=%s"' % ch) in c.get("/chat?view=list").get_data(as_text=True) or ("#" + slug) in c.get("/chat?view=list").get_data(as_text=True)


def test_picked_people_channel_is_closed_to_everyone_else():
    ch = _channel(_as(COACH), "Captains", audience="people", person=[str(ANA)])
    ana, ben = _as(ANA), _as(BEN)
    assert ana.get("/chat?c=" + ch).status_code == 200
    _seen_from(ch, BEN, COACH)
    mid = _say(ana, ch, "Lineup secret: Ben sits out Sunday")
    pid = int(ana.post("/polls/new", data={"csrf": _csrf(ana, "/polls/new?c=" + ch), "c": ch, "title": "Cap?", "q0_text": "Who?",
                                              "q0_multi": "0", "q0_opt": ["A", "B"]}).headers["Location"].split("poll=")[1])
    _refused(ben, ch, mid, pid)
    assert all("Lineup secret" not in (m.get("body") or "") for m in ben.get("/api/messages?c=team").get_json())
    with A.app.test_request_context("/"):
        d = A.db()
        # Unread counts, pushes and the people count follow the channel's members.
        assert A.chat_unread_n(d, BEN, ch) >= 1 and A.chat_unread_n(d, COACH, ch) >= 1
        assert "#captains" not in A._unread_bits(d, BEN)[1]
        assert "#captains" in A._unread_bits(d, COACH)[1]
        ids = {m["id"] for m in A.chat_push_recipients(d, ch, ANA)}
        assert ids == {COACH} and A.channel_member_ids(d, ch) == {ANA, COACH}
    # The creator and an admin still read it; a coach who isn't in it doesn't.
    assert _as(COACH).get("/api/messages?c=" + ch).status_code == 200
    assert _as(ADMIN).get("/api/messages?c=" + ch).status_code == 200
    assert _as(COACH2).get("/api/messages?c=" + ch).status_code == 403
    # Lists: the Chat list and the Channels page show it only to people who can read it.
    assert _listed(ana, ch) and not _listed(ben, ch)
    assert "#Captains" not in _as(COACH2).get("/chat/channels").get_data(as_text=True)
    assert "#Captains" in _as(ADMIN).get("/chat/channels").get_data(as_text=True)


def test_unread_badge_skips_channels_you_are_not_in():
    ch = _channel(_as(COACH), "Coach desk", audience="role", role="coach")
    with A.app.test_request_context("/"):
        d = A.db()
        A.mark_chat_read(d, BEN, "team")
        d.commit()
    _seen_from(ch, BEN, COACH2)
    with A.app.test_request_context("/"):
        d = A.db()
        base = A.chat_tab_unread(d, BEN, False)
        coach_base = A.chat_tab_unread(d, COACH2, True)
    _say(_as(COACH), ch, "Staff only")
    with A.app.test_request_context("/"):
        d = A.db()
        assert A.chat_tab_unread(d, BEN, False) == base
        assert A.chat_tab_unread(d, COACH2, True) == coach_base + 1


def test_role_channel_follows_coach_access():
    ch = _channel(_as(COACH), "Coaches lounge", audience="role", role="coach")
    mid = _say(_as(COACH), ch, "Pay rates are changing")
    assert _as(COACH2).get("/api/messages?c=" + ch).status_code == 200
    _refused(_as(ANA), ch, mid)
    athletes = _channel(_as(COACH2), "Athletes", audience="role", role="athlete")
    assert _as(ANA).get("/api/messages?c=" + athletes).status_code == 200
    assert _as(COACH).get("/api/messages?c=" + athletes).status_code == 403
    assert _as(COACH2).get("/api/messages?c=" + athletes).status_code == 200  # made it


def test_sport_channel_is_for_people_in_that_sport():
    import clubadmin
    with A.app.app_context():
        d = A.db()
        prog = clubadmin.programs(d)[0]
        day = (A.today_pt() + dt.timedelta(days=3)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, title, sport) VALUES(?,?,?,?)", (day, "19:00", "Practice", prog["name"])).lastrowid
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, ANA))
        d.commit()
        slug = prog["slug"]
    ch = _channel(_as(ADMIN), "Sport crew", audience="sport", sport=slug)
    mid = _say(_as(ANA), ch, "See you in the water")
    _refused(_as(BEN), ch, mid)
    with A.app.app_context():
        assert A.channel_member_ids(A.db(), ch) == {ANA, ADMIN}


def test_everyone_channels_and_old_rooms_stay_open_and_chat_email_skips_non_members():
    open_ch = _channel(_as(COACH), "Social", audience="everyone")
    assert _as(BEN).get("/api/messages?c=" + open_ch).status_code == 200
    assert _as(BEN).get("/api/messages?c=ch:old-room").status_code == 200  # no saved rule: the whole team, as before
    ch = _channel(_as(COACH), "Carpool", audience="people", person=[str(ANA)])
    now = dt.datetime.now(dt.timezone.utc)
    with A.app.test_request_context("/"):
        d = A.db()
        at = (now - dt.timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M:%S")
        d.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)", (ANA, "Pickup at 6", ch, at))
        d.commit()
        SENT.clear()
        A.run_chat_emails(d, now)
        to = {s[0] for s in SENT if "Pickup at 6" in s[2]}
        assert "ben@example.com" not in to and "chanadmin@example.com" not in to and "ada@example.com" not in to
        assert to <= {"cole@example.com"}


def test_old_ask_rooms_show_members_only_their_own_notes():
    ana, ben = _as(ANA), _as(BEN)
    mid = _say(ana, "ask:board", "Private: no money this month")
    with A.app.app_context():
        A.db().execute("UPDATE messages SET image='nope.webp' WHERE id=?", (mid,)); A.db().commit()
    _say(ben, "ask:board", "Ben's own note")
    for c, sees in ((ben, False), (ana, True)):
        bodies = [m["body"] for m in c.get("/api/messages?c=ask:board").get_json()]
        assert ("Private: no money this month" in bodies) is sees
        assert ("Private: no money this month" in c.get("/chat?c=ask:board").get_data(as_text=True)) is sees
    assert "Ben's own note" in [m["body"] for m in ben.get("/api/messages?c=ask:board").get_json()]
    token = _csrf(ben)
    assert ben.get("/media/%d/full" % mid).status_code == 403
    assert ben.get("/api/messages/%d/reactors" % mid).status_code == 403
    assert ben.post("/api/messages/%d/react" % mid, json={"emoji": "👍"}, headers={"X-CSRF": token}).status_code == 403
    ben.post("/api/messages?c=ask:board", json={"body": "quoting", "reply_to": mid}, headers={"X-CSRF": token})
    mine = [m for m in ben.get("/api/messages?c=ask:board").get_json() if m["body"] == "quoting"][0]
    assert "no money" not in str(mine)
    _say(ana, "ask:coaches", "Private: knee injury")
    assert "Private: knee injury" not in str(ben.get("/api/messages?c=ask:coaches").get_json())
    assert "Private: knee injury" in str(_as(COACH).get("/api/messages?c=ask:coaches").get_json())


def test_coaches_and_admins_only_channel_is_read_and_react_for_members():
    """Who can post · Coaches and admins only: members read, react and vote; only coaches and admins post."""
    ch = _channel(_as(COACH), "Announcements", who_posts="staff")
    ana = _as(ANA)
    mid = _say(_as(COACH), ch, "Pool is closed Friday")
    _say(_as(COACH2), ch, "Bring fins Sunday")
    _say(_as(ADMIN), ch, "Dues are due Monday")
    coach = _as(COACH)
    pid = int(coach.post("/polls/new", data={"csrf": _csrf(coach, "/polls/new?c=" + ch), "c": ch, "title": "Sat?",
                                             "q0_text": "Coming?", "q0_multi": "0", "q0_opt": ["Yes", "No"]}).headers["Location"].split("poll=")[1])
    # A member reads it and sees why there's no message box.
    page = ana.get("/chat?c=" + ch).get_data(as_text=True)
    assert "Only coaches and admins post here." in page and "<form id=f data-nonav hidden>" in page
    assert ana.get("/api/messages?c=" + ch).status_code == 200
    # ...but can't post, reply, send a photo or start a poll.
    token = _csrf(ana)
    r = ana.post("/api/messages?c=" + ch, json={"body": "can I?"}, headers={"X-CSRF": token})
    assert r.status_code == 403 and r.get_json()["error"] == "Only coaches and admins post in this channel."
    assert ana.post("/api/messages?c=" + ch, json={"body": "re", "reply_to": mid}, headers={"X-CSRF": token}).status_code == 403
    assert ana.post("/api/messages?c=" + ch, data={"csrf": token, "body": "pic"}, headers={"X-CSRF": token}).status_code == 403
    assert ana.get("/polls/new?c=" + ch).status_code == 403
    assert ana.post("/polls/new", data={"csrf": token, "c": ch, "title": "x", "q0_text": "y", "q0_opt": ["a", "b"]}).status_code == 403
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM messages WHERE channel=? AND member_id=?", (ch, ANA)).fetchone()
    # Reacting and voting stay open.
    assert ana.post("/api/messages/%d/react" % mid, json={"emoji": "👍"}, headers={"X-CSRF": token}).status_code == 200
    with A.app.app_context():
        q, opt = A.db().execute("""SELECT q.id, o.id FROM poll_questions q JOIN poll_options o ON o.question_id=q.id
            WHERE q.poll_id=? ORDER BY o.ord LIMIT 1""", (pid,)).fetchone()
    assert ana.post("/polls/%d" % pid, data={"csrf": _csrf(ana, "/polls/%d" % pid), "q%d" % q: str(opt)}).status_code == 302
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM poll_votes WHERE member_id=? AND option_id=?", (ANA, opt)).fetchone()
    # Coaches see the box; switching the channel back to Everyone in it opens posting to members again.
    assert "Only coaches and admins post here." not in _as(COACH2).get("/chat?c=" + ch).get_data(as_text=True)
    admin = _as(ADMIN)
    slug = ch.split(":", 1)[1]
    assert admin.post("/chat/channels", data={"csrf": _csrf(admin, "/chat/channels"), "edit": slug, "title": "Announcements",
                                              "audience": "everyone", "who_posts": "everyone", "can_leave": "1"}).status_code == 302
    _say(ana, ch, "Thanks coach")
    assert "Only coaches and admins post here." not in ana.get("/chat?c=" + ch).get_data(as_text=True)
