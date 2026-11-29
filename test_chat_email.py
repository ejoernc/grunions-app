"""Team-chat messages someone hasn't seen for 30 minutes go out as one email: the thread, each message cut to about
half with an ellipsis, the newest marked, and a View conversation button. Only chat members; never twice."""
import datetime as dt
import os
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "chatadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A

SENT = []
A.send_email = lambda to, subject, text, html=None, ics=None: SENT.append((to, subject, text, html))
A.smtp_ready = lambda: True


def _member(d, first, email, **cols):
    d.execute("INSERT INTO members(first, last, email, role, joined) VALUES(?,?,?,?,1)", (first, "Tester", email, "athlete"))
    mid = d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
    for k, v in cols.items(): d.execute("UPDATE members SET %s=? WHERE id=?" % k, (v, mid))
    return mid


def _say(d, mid, body, ch, minutes_ago, now):
    at = (now - dt.timedelta(minutes=minutes_ago)).strftime("%Y-%m-%d %H:%M:%S")
    return d.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)", (mid, body, ch, at)).lastrowid


def test_half_text():
    assert A.half_text("See you there") == "See you there"
    long = "Bring your caps and suits tonight, we are scrimmaging the masters team at seven sharp so warm up early please"
    out = A.half_text(long)
    assert out.endswith("…") and len(out) < len(long) and long.startswith(out[:-1])


def test_unread_team_chat_emails_once_after_30_minutes():
    now = dt.datetime.now(dt.timezone.utc)
    with A.app.test_request_context("/"):
        d = A.db()
        ana = _member(d, "Ana", "ana@example.com")
        ben = _member(d, "Ben", "ben@example.com")
        cy = _member(d, "Cy", "cy@example.com", chat_email=0)
        dee = _member(d, "Dee", "dee@example.com")
        for m in (ana, ben, cy, dee):
            d.execute("INSERT OR REPLACE INTO chat_reads(member_id, channel, last_read) VALUES(?,?,0)", (m, "team"))
        _say(d, ana, "Pool is open early tonight", "team", 45, now)
        last = _say(d, ana, "Bring your caps and suits tonight, we are scrimmaging the masters team at seven sharp so warm up early please", "team", 40, now)
        A.mark_chat_read(d, dee, "team")  # Dee saw them
        d.commit()
        SENT.clear()
        assert A.run_chat_emails(d, now) >= 1
        to = [s[0] for s in SENT]
        assert "ben@example.com" in to
        assert "ana@example.com" not in to   # her own messages
        assert "cy@example.com" not in to    # turned off
        assert "dee@example.com" not in to   # already read
        subj, text, html = [s[1:] for s in SENT if s[0] == "ben@example.com"][0]
        assert subj == "2 new messages in #everyone"
        assert "Pool is open early tonight" in html and "View conversation" in html and "LATEST" in html
        assert "…" in html and "warm up early please" not in html
        assert "/chat?c=team" in html and "/chat-emails/off/" in html
        # Same unseen messages: no second email.
        SENT.clear()
        A.run_chat_emails(d, now)
        assert "ben@example.com" not in [s[0] for s in SENT]
        # A brand-new message waits its 30 minutes.
        _say(d, ana, "Gate code is 4412", "team", 5, now); d.commit()
        A.run_chat_emails(d, now)
        assert "ben@example.com" not in [s[0] for s in SENT]
        later = now + dt.timedelta(minutes=30)
        A.run_chat_emails(d, later)
        got = [s for s in SENT if s[0] == "ben@example.com"]
        assert len(got) == 1 and got[0][1] == "1 new message in #everyone" and "Gate code is 4412" in got[0][3]
        assert "Pool is open early tonight" not in got[0][3]


def test_only_chat_members_and_not_dms():
    now = dt.datetime.now(dt.timezone.utc)
    with A.app.test_request_context("/"):
        d = A.db()
        ana = d.execute("SELECT id FROM members WHERE email='ana@example.com'").fetchone()[0]
        ben = d.execute("SELECT id FROM members WHERE email='ben@example.com'").fetchone()[0]
        _say(d, ana, "dm hello there", "dm:%d:%d" % (min(ana, ben), max(ana, ben)), 50, now)
        _say(d, ana, "board only note", "board", 50, now); d.commit()
        SENT.clear()
        A.run_chat_emails(d, now)
        assert not [s for s in SENT if "dm hello" in (s[3] or "")]
        assert not [s for s in SENT if s[0] == "ben@example.com" and "board only" in (s[3] or "")]


def test_unsubscribe_link_and_setting():
    with A.app.test_request_context("/"):
        d = A.db()
        ben = d.execute("SELECT id FROM members WHERE email='ben@example.com'").fetchone()[0]
    c = A.app.test_client()
    r = c.get("/chat-emails/off/" + A.chat_email_token(ben))
    assert r.status_code == 200 and b"off" in r.data
    with A.app.test_request_context("/"):
        assert A.db().execute("SELECT chat_email FROM members WHERE id=?", (ben,)).fetchone()[0] == 0
