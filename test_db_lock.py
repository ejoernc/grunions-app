"""Dec 17, 2026: the live app returned an error on every page for a few minutes. Every connection runs the schema and
migrations, which write, so every page (even the icon and sw.js) needed SQLite's one write lock, and a connection that
held it took the whole app down. A page now carries on reading when the lock is held, and counting unread (which
push_member does before every push) no longer leaves the write lock held when it has nothing to write."""
import os
import sqlite3
import tempfile
import time

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "lock-admin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A


def _setup():
    with A.app.app_context():
        d = A.db()
        d.execute("INSERT INTO members(first, last, email, role, joined, phone) VALUES('Lena', 'Lk', 'lena.lk@example.com', 'athlete', 1, '555-0100')")
        d.commit()
        return d.execute("SELECT id FROM members WHERE email='lena.lk@example.com'").fetchone()[0]


MID = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def test_pages_still_load_while_another_connection_holds_the_write_lock():
    assert _as(MID).get("/practices").status_code == 200  # live files have every column already; this adds them here
    holder = sqlite3.connect(os.environ["GRUNIONS_DB"])
    holder.execute("BEGIN IMMEDIATE")
    try:
        t = time.monotonic()
        res = _as(MID).get("/practices")
        took = time.monotonic() - t
    finally:
        holder.rollback(); holder.close()
    assert res.status_code == 200
    assert took < 4, "waited %.1fs for the lock" % took


def test_counting_unread_does_not_leave_the_write_lock_held():
    with A.app.app_context():
        d = A.db()
        d.commit()
        member = d.execute("SELECT * FROM members WHERE id=?", (MID,)).fetchone()
        A.compute_unread(d, member)
        assert not d.in_transaction


def test_a_cancelled_practice_still_gets_its_unseen_notice():
    with A.app.app_context():
        d = A.db()
        day = (A.today_pt() + A.dt.timedelta(days=2)).isoformat()
        pid = d.execute("INSERT INTO practices(date, start, end, location, cancelled) VALUES(?, '19:00', '20:30', 'Pool', 1)", (day,)).lastrowid
        d.commit()
        A.ensure_cancel_notices(d, MID)
        row = d.execute("SELECT seen_at FROM practice_notices WHERE practice_id=? AND member_id=? AND kind='cancel'", (pid, MID)).fetchone()
        assert row is not None and row["seen_at"] is None
        assert not d.in_transaction
