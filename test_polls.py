"""Polls in coaches chats: create, vote, results, anonymity, ending, end time, access, and emails."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "polladmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import polls

SENT = []
A.send_email = lambda to, subject, text, html=None, ics=None: SENT.append((to, subject, text))


def _member(first, email, role="athlete", admin=0):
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


def _csrf(c, path):
    html = c.get(path).get_data(as_text=True)
    return re.search(r'name=csrf value="([^"]+)"', html).group(1)


def _new_poll(c, ch="coaches", **extra):
    data = {"csrf": _csrf(c, "/polls/new?c=" + ch), "c": ch, "title": "Sunday?", "q0_text": "Add a Sunday practice?",
            "q0_multi": "0", "q0_opt": ["9am", "4pm", "No"], "q1_text": "Drills", "q1_multi": "1", "q1_opt": ["6 on 5", "Shooting"]}
    data.update(extra)
    r = c.post("/polls/new", data=data)
    if r.status_code != 302:
        return r
    # Preview -> back in the chat with the poll attached; it posts when they send.
    pid = int(r.headers["Location"].split("poll=")[1])
    token = _csrf(c, "/notifications")
    sent = c.post("/api/messages?c=" + ch, json={"body": "", "poll_id": pid}, headers={"X-CSRF": token})
    assert sent.status_code == 200, sent.get_data(as_text=True)
    return r


def _latest_poll():
    with A.app.app_context():
        d = A.db(); polls.ensure(d)
        return d.execute("SELECT * FROM polls ORDER BY id DESC LIMIT 1").fetchone()


def _qopts(pid):
    with A.app.app_context():
        d = A.db()
        return [(q["id"], [o["id"] for o in q["options"]]) for q in polls.questions(d, pid)]


ADMIN = _member("Ada", "polladmin@example.com", admin=1)
COACH = _member("Cole", "cole@example.com", role="coach")
COACH2 = _member("Cara", "cara@example.com", role="coach")
PLAYER = _member("Pat", "pat@example.com")


def test_create_vote_results_and_access():
    SENT.clear()
    admin = _as(ADMIN)
    r = _new_poll(admin)
    assert r.status_code == 302 and "/chat?c=coaches&poll=" in r.headers["Location"]
    p = _latest_poll()
    assert p["channel"] == "coaches" and p["title"] == "Sunday?"
    with A.app.app_context():
        msg = A.db().execute("SELECT * FROM messages WHERE id=?", (p["message_id"],)).fetchone()
    assert msg["poll_id"] == p["id"] and msg["channel"] == "coaches"
    # Emails go to people in the chat, not the creator, not players.
    to = {t for t, _s, _x in SENT}
    assert "cole@example.com" in to and "cara@example.com" in to
    assert "polladmin@example.com" not in to and "pat@example.com" not in to
    assert any("/polls/%d" % p["id"] in x for _t, _s, x in SENT)

    (q0, o0), (q1, o1) = _qopts(p["id"])
    coach = _as(COACH)
    r = coach.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach, "/polls/%d" % p["id"]), "q%d" % q0: [o0[0], o0[1]], "q%d" % q1: [o1[0], o1[1]]})
    assert r.status_code == 302
    with A.app.app_context():
        votes = A.db().execute("SELECT question_id, option_id FROM poll_votes WHERE member_id=?", (COACH,)).fetchall()
    picked = {(v[0], v[1]) for v in votes}
    assert picked == {(q0, o0[0]), (q1, o1[0]), (q1, o1[1])}  # single choice keeps one; multi keeps both

    page = coach.get("/polls/%d" % p["id"]).get_data(as_text=True)
    assert "data-voters=" in page and "<template id=pv" in page and "Cole" in page.split("<template id=pv", 1)[1]  # votes visible by default, in Who voted (D-048)
    sticky = coach.get("/api/polls/sticky?c=coaches").get_json()["html"]
    assert "Results" in sticky  # answered: collapsed bar
    sticky2 = _as(COACH2).get("/api/polls/sticky?c=coaches").get_json()["html"]
    assert "Vote" in sticky2  # unanswered: asks for a vote

    player = _as(PLAYER)
    assert player.get("/polls/%d" % p["id"]).status_code == 404
    assert player.get("/polls/new?c=team").status_code == 200  # #everyone has polls
    for ch in ("team", "board", "coaches", "coach:swimming", "ch:announcements", "practice:5"):
        assert polls.enabled(ch), ch
    for ch in ("dm:1:2", "grp:friends", "req:3", "ask:water-polo", "ask:board", ""):
        assert not polls.enabled(ch), ch
    assert player.get("/polls/new?c=dm:1:2").status_code == 404


def test_anonymous_hides_names_and_end_poll():
    admin = _as(ADMIN)
    _new_poll(admin, anonymous="1", title="Secret")
    p = _latest_poll()
    (q0, o0), (q1, o1) = _qopts(p["id"])
    coach = _as(COACH)
    coach.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach, "/polls/%d" % p["id"]), "q%d" % q0: o0[2], "q%d" % q1: o1[0]})
    page = coach.get("/polls/%d" % p["id"]).get_data(as_text=True)
    assert "ANONYMOUS" in page and "Cole T." not in page  # the kicker says it (Poll card · ANONYMOUS)
    # Only the creator or an admin can end it.
    coach2 = _as(COACH2)
    assert coach2.post("/polls/%d/end" % p["id"], data={"csrf": _csrf(coach2, "/notifications")}).status_code == 403
    assert admin.post("/polls/%d/end" % p["id"], data={"csrf": _csrf(admin, "/polls/%d" % p["id"])}).status_code == 302
    r = coach2.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach2, "/notifications"), "q%d" % q0: o0[0], "q%d" % q1: o1[0]})
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM poll_votes WHERE member_id=? AND question_id=?", (COACH2, q0)).fetchone()
    listing = coach.get("/chat/polls?c=coaches").get_data(as_text=True)
    assert "Closed" in listing and "Secret" in listing


def test_end_time_and_validation_and_email_opt_out():
    admin = _as(ADMIN)
    r = _new_poll(admin, ends_at="2001-01-01T09:00")
    assert r.status_code == 200 and "future" in r.get_data(as_text=True)
    r = _new_poll(admin, q0_opt=["only one"], q1_text="", q1_opt=[])
    assert r.status_code == 200 and "at least two options" in r.get_data(as_text=True)
    with A.app.app_context():
        d = A.db(); polls.ensure(d)
        d.execute("UPDATE members SET poll_email=0 WHERE id=?", (COACH,)); d.commit()
    SENT.clear()
    _new_poll(admin, title="Timed", ends_at="2099-01-01T09:00")
    assert "cole@example.com" not in {t for t, _s, _x in SENT} and "cara@example.com" in {t for t, _s, _x in SENT}
    p = _latest_poll()
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE polls SET ends_at='2001-01-01T09:00' WHERE id=?", (p["id"],)); d.commit()
        assert polls.is_closed(polls.get(d, p["id"]), A.wall_pt())


def test_edit_keeps_votes_and_others_can_add_options_without_new_emails():
    admin = _as(ADMIN)
    _new_poll(admin, title="Editable", allow_add="1")
    p = _latest_poll()
    assert p["allow_add"] == 1
    (q0, o0), (q1, o1) = _qopts(p["id"])
    coach = _as(COACH)
    coach.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach, "/polls/%d" % p["id"]), "q%d" % q0: o0[0], "q%d" % q1: o1[0]})
    # Only the creator or an admin can edit.
    assert coach.get("/polls/%d/edit" % p["id"]).status_code == 403
    SENT.clear()
    r = admin.post("/polls/%d/edit" % p["id"], data={"csrf": _csrf(admin, "/polls/%d/edit" % p["id"]), "title": "Renamed",
                                                      "qt%d" % q0: "Sunday practice time?", "ot%d" % o0[0]: "9:00 AM",
                                                      "new%d" % q0: ["Noon"], "allow_add": "1"})
    assert r.status_code == 302
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT title FROM polls WHERE id=?", (p["id"],)).fetchone()[0] == "Renamed"
        assert d.execute("SELECT text FROM poll_options WHERE id=?", (o0[0],)).fetchone()[0] == "9:00 AM"
        # The vote on the renamed option is still there.
        assert d.execute("SELECT 1 FROM poll_votes WHERE member_id=? AND option_id=?", (COACH, o0[0])).fetchone()
        assert d.execute("SELECT COUNT(*) FROM poll_options WHERE question_id=?", (q0,)).fetchone()[0] == 4
    # A voter adds their own option; it becomes their pick. No emails go out for edits or added options.
    coach2 = _as(COACH2)
    coach2.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach2, "/polls/%d" % p["id"]), "add%d" % q0: "Sunday 6pm", "q%d" % q1: o1[1]})
    with A.app.app_context():
        d = A.db()
        new_id = d.execute("SELECT id FROM poll_options WHERE question_id=? AND text='Sunday 6pm'", (q0,)).fetchone()[0]
        assert d.execute("SELECT 1 FROM poll_votes WHERE member_id=? AND option_id=?", (COACH2, new_id)).fetchone()
    assert SENT == []
    # When the poll doesn't allow it, typed options are ignored.
    _new_poll(admin, title="Closed list")
    p2 = _latest_poll()
    (a0, b0), (a1, b1) = _qopts(p2["id"])
    coach2.post("/polls/%d" % p2["id"], data={"csrf": _csrf(coach2, "/polls/%d" % p2["id"]), "add%d" % a0: "Sneaky", "q%d" % a0: b0[0], "q%d" % a1: b1[0]})
    with A.app.app_context():
        assert not A.db().execute("SELECT 1 FROM poll_options WHERE question_id=? AND text='Sneaky'", (a0,)).fetchone()


def test_closing_keeps_the_original_card_and_tracker_bar():
    admin = _as(ADMIN)
    _new_poll(admin, title="Auto results")
    p = _latest_poll()
    (q0, o0), (q1, o1) = _qopts(p["id"])
    coach = _as(COACH)
    coach.post("/polls/%d" % p["id"], data={"csrf": _csrf(coach, "/polls/%d" % p["id"]), "q%d" % q0: o0[1], "q%d" % q1: o1[0]})
    import components
    with A.app.app_context():
        d = A.db()
        s = polls.summary(d, polls.get(d, p["id"]), COACH, A.wall_pt(), lambda i: "x")
    bar = str(components.poll_bar(s))
    assert "rg-polltrk" in bar and "100%" in bar  # answered and live: tracker of the leading answer
    admin.post("/polls/%d/end" % p["id"], data={"csrf": _csrf(admin, "/polls/%d" % p["id"])})
    with A.app.app_context():
        d = A.db()
        # Closing doesn't repost: the original card just shows Closed.
        rows = d.execute("SELECT body FROM messages WHERE poll_id=? ORDER BY id", (p["id"],)).fetchall()
        assert [r[0] for r in rows] == ["📊 Poll: Auto results"]
        assert polls.is_closed(polls.get(d, p["id"]), A.wall_pt())
    _new_poll(admin, title="Timed results", ends_at="2099-01-01T09:00")
    p2 = _latest_poll()
    with A.app.app_context():
        d = A.db()
        d.execute("UPDATE polls SET ends_at='2001-01-01T09:00' WHERE id=?", (p2["id"],)); d.commit()
    # Closed polls drop off the sticky bar.
    assert "Timed results" not in coach.get("/api/polls/sticky?c=coaches").get_json()["html"]


def test_preview_is_private_until_sent_and_title_can_be_the_question():
    admin = _as(ADMIN)
    SENT.clear()
    r = admin.post("/polls/new", data={"csrf": _csrf(admin, "/polls/new?c=coaches"), "c": "coaches",
                                         "title": "Sunday practice at 9am?", "q0_text": "", "q0_multi": "0", "q0_opt": ["Yes", "No"]})
    assert r.status_code == 302 and "poll=" in r.headers["Location"]
    pid = int(r.headers["Location"].split("poll=")[1])
    with A.app.app_context():
        d = A.db()
        assert polls.questions(d, pid)[0]["text"] == "Sunday practice at 9am?"  # title used as the question
        assert polls.get(d, pid)["message_id"] is None
    assert SENT == []  # nothing goes out on preview
    coach = _as(COACH)
    assert "Sunday practice at 9am?" not in coach.get("/api/polls/sticky?c=coaches").get_json()["html"]
    assert coach.get("/api/polls/%d/draft?c=coaches" % pid).status_code == 404  # only the creator sees the preview
    assert admin.get("/api/polls/%d/draft?c=coaches" % pid).status_code == 200
    token = _csrf(admin, "/notifications")
    r = admin.post("/api/messages?c=coaches", json={"body": "Thoughts on adding Sundays?", "poll_id": pid}, headers={"X-CSRF": token})
    assert r.status_code == 200
    with A.app.app_context():
        d = A.db()
        p = polls.get(d, pid)
        msg = d.execute("SELECT body, poll_id FROM messages WHERE id=?", (p["message_id"],)).fetchone()
        assert msg["body"] == "Thoughts on adding Sundays?" and msg["poll_id"] == pid
    assert "cara@example.com" in {t for t, _s, _x in SENT}  # emails go out when it's sent (Cole opted out earlier)
    # A sent poll can't be sent again.
    again = admin.post("/api/messages?c=coaches", json={"body": "x", "poll_id": pid}, headers={"X-CSRF": token})
    assert again.status_code == 400


def test_chat_list_line_shows_active_poll_until_it_closes():
    admin = _as(ADMIN)
    _new_poll(admin, title="Line test")
    p = _latest_poll()
    with A.app.app_context():
        d = A.db()
        line, _when = A.channel_preview(d, "coaches")
        assert line.startswith("📊 ") and "Active Poll" in line and "Line test" in line and "📊 Poll:" not in line
        for q in d.execute("SELECT id FROM polls WHERE closed_at=''").fetchall():
            d.execute("UPDATE polls SET closed_at='2026-01-01T00:00:00' WHERE id=?", (q[0],))
        d.commit()
        line, _when = A.channel_preview(d, "coaches")
        assert "Active Poll" not in line and line.endswith("Line test")


def test_poll_email_has_answer_button_and_push_opens_the_poll():
    html_sent, pushes = [], []
    A.send_email = lambda to, subject, text, html=None, ics=None: (SENT.append((to, subject, text)), html_sent.append(html))
    real_push = A.push_member
    A.push_member = lambda d, m, kind, title, line, url: pushes.append(url)
    try:
        admin = _as(ADMIN)
        _new_poll(admin, title="Button poll", ends_at="2099-01-01T18:00")
        p = _latest_poll()
        assert html_sent and all(h and "Answer the poll" in h and "/polls/%d" % p["id"] in h and "Turn off poll emails" in h for h in html_sent)
        assert "Jan 1, 6 PM" in html_sent[0]
        assert pushes and all(u == "/polls/%d" % p["id"] for u in pushes)
    finally:
        A.push_member = real_push
        A.send_email = lambda to, subject, text, html=None, ics=None: SENT.append((to, subject, text))


def test_new_poll_page_matches_the_a5_frame():
    # Figma A5 · 12: Input "Title", One answer / Several, labelled options with ✕, library toggles.
    c = A.app.test_client()
    import re as _re
    tok = _re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get("/join").get_data(as_text=True)).group(1)
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=tok, first="Pia", last="Poll", email="pia.poll12@example.com", phone="1"))
    page = c.get("/polls/new?c=team").get_data(as_text=True)
    assert "<span>Title</span>" in page and ">One answer<" in page and ">Several<" in page and "Pick any" not in page
    assert "data-optx" in page and "Only counts show, not who voted" in page and "<h1" not in page.split("rg-pollnew", 1)[1].split("</form>", 1)[0]


def test_poll_end_label_is_the_weekday_within_a_week():
    import datetime as _dt, polls as _P
    now = _dt.datetime(2026, 12, 7, 9, 0)  # a Monday
    assert _P.when_short("2026-12-11T21:00", now) == "Fri"
    assert _P.when_short("2026-12-07T21:00", now) == "Today"
    assert _P.when_short("2026-12-20T21:00", now) == "Dec 20"


def test_poll_page_shows_results_after_voting_and_change_vote_reopens_the_choices():
    # Figma A5 · 15/16: vote view with option rows; once voted, the results card + Change vote.
    import re as _re
    c = A.app.test_client()
    tok = _re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get("/join").get_data(as_text=True)).group(1)
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=tok, first="Vic", last="Vote", email="vic.vote16@example.com", phone="1"))
    with A.app.app_context():
        d = A.db(); import polls as P; P.ensure(d)
        mid = d.execute("SELECT id FROM members WHERE email='vic.vote16@example.com'").fetchone()[0]
        pid = P.create(d, "team", mid, "Which night?", False, "", [{"text": "Which night?", "multi": False, "options": ["Thu", "Fri"]}], "2026-12-07T08:00")
        d.execute("UPDATE polls SET message_id=-1 WHERE id=?", (pid,)); d.commit()
    page = c.get("/polls/%d" % pid).get_data(as_text=True)
    assert "class=rg-pollvote" in page and "Change vote" not in page
    with A.app.app_context():
        d = A.db(); q = d.execute("SELECT id FROM poll_questions WHERE poll_id=?", (pid,)).fetchone()[0]
        o = d.execute("SELECT id FROM poll_options WHERE question_id=? ORDER BY ord", (q,)).fetchone()[0]
        d.execute("INSERT INTO poll_votes(question_id, option_id, member_id, at) VALUES(?,?,?,?)", (q, o, mid, "2026-12-07")); d.commit()
    page = c.get("/polls/%d" % pid).get_data(as_text=True)
    assert "RESULTS · YOU VOTED THU" in page and "Change vote" in page and "class=rg-pollvote" not in page
    assert "class=rg-pollvote" in c.get("/polls/%d?change=1" % pid).get_data(as_text=True)
