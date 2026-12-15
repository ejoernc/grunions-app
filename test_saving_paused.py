"""Saving paused for the move to Postgres (D-156): while the platform switch saving_paused is on, no request, job or
background thread changes any database file, pages still open, and a save is refused with a message instead of being
dropped silently. Run: python -m pytest -q test_saving_paused.py"""
import hashlib
import os
import re
import sqlite3
import tempfile
import threading

D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="pause.admin@example.com", DEV_SHOW_LINKS="0", GRUNIONS_SCHEDULER="0",
                  GRUNIONS_SHEET_SYNC="0")
for k in ("GRUNIONS_DB", "GRUNIONS_UPLOADS", "REGULARS_PLATFORM_DB", "REGULARS_DB"):
    os.environ.pop(k, None)

import pytest  # noqa: E402

import app as A  # noqa: E402
import flags  # noqa: E402
import store  # noqa: E402


def csrf(c, p="/join"):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c), first=first, last=last, email=email, phone="1"))
    return c


def files():
    """Every file in the data folder, with the SHA-256 of its bytes: a new, changed or deleted file shows."""
    out = {}
    for root, _, names in os.walk(D):
        for n in names:
            p = os.path.join(root, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, D)] = hashlib.sha256(f.read()).hexdigest()
    return out


def pause(on):
    flags.main(["--data-dir", D, "set", "platform", "saving_paused", "on" if on else "off"])


def pages():
    """Every GET route with no parameters, but the ones that end the session."""
    return sorted(r.rule for r in A.app.url_map.iter_rules()
                  if "GET" in r.methods and not r.arguments and r.rule not in ("/logout", "/static"))


@pytest.fixture(scope="module")
def admin():
    c = join("Pat", "Admin", "pause.admin@example.com")
    join("Rae", "Member", "rae.pause@example.com")
    yield c
    pause(False)


def _crawl(c):
    return {p: c.get(p).status_code for p in pages()}


def test_pages_open_and_no_file_changes_while_paused(admin):
    before = _crawl(admin)  # unpaused: anything a first visit sets up is in place
    _crawl(admin)
    me = sqlite3.connect(A.DB)
    me.execute("INSERT INTO notices(member_id, body) SELECT id, 'Read me' FROM members WHERE email='pause.admin@example.com'")
    me.commit(); me.close()  # a page marks it seen as it shows it: a write on a GET, which the pause must keep from landing
    pause(True)
    snap = files()
    during = _crawl(admin)
    assert files() == snap
    assert sqlite3.connect(A.DB).execute("SELECT seen FROM notices WHERE body='Read me'").fetchone()[0] == 0
    broken = {p: (before[p], during[p]) for p in before if during[p] != before[p]}
    assert not broken, broken  # a page answers the same while paused
    assert len(during) > 50


def test_a_save_is_refused_with_a_message(admin):
    pause(True)
    snap = files()
    token = csrf(admin, "/profile")
    form = admin.post("/profile", data={"csrf": token, "first": "Changed"},
                      headers={"Sec-Fetch-Mode": "navigate", "Referer": "http://localhost/profile?tab=me"})
    assert form.status_code == 302 and form.headers["Location"].endswith("/profile?tab=me")
    assert A.PAUSED_SAVE in admin.get("/practices").get_data(as_text=True)  # the toast
    fetch = admin.post("/api/push/subscribe", json={}, headers={"Sec-Fetch-Mode": "cors", "X-CSRF": token})
    assert fetch.status_code == 503 and fetch.headers["Retry-After"] and A.PAUSED_SAVE in fetch.get_data(as_text=True)
    off_site = admin.post("/profile", data={"csrf": token}, headers={"Accept": "text/html", "Referer": "https://evil.example/x"})
    assert off_site.headers["Location"].endswith("/practices")
    assert files() == snap
    pause(False)
    assert admin.post("/api/push/subscribe", json={}, headers={"X-CSRF": token}).status_code != 503


def test_jobs_and_background_threads_change_nothing(admin):
    pause(True)
    snap = files()
    ran = []
    A.each_group(lambda: ran.append(1))
    assert ran == []  # skipped while paused
    with A.app.test_request_context("/"):
        A._hold_while_paused()
        done = threading.Event()

        def write():
            d = A.open_db()
            d.execute("UPDATE members SET first='Thread' WHERE email='rae.pause@example.com'")
            d.commit()
            d.close()
            done.set()
        A.start_bg(write)
        assert done.wait(10)
        A._release_hold(None)
    assert files() == snap
    pause(False)
    A.each_group(lambda: ran.append(1))
    assert ran


def test_the_switch_is_platform_only(admin, capsys):
    with pytest.raises(SystemExit) as e:
        flags.main(["--data-dir", D, "set", "grunions", "saving_paused", "on"])
    assert "platform only" in str(e.value)
    g = sqlite3.connect(A.DB)
    g.execute("INSERT OR REPLACE INTO group_flags(key, value, set_at, set_by) VALUES('saving_paused', 1, '', 'test')")
    g.commit(); g.close()
    assert A.saving_paused() is False  # a group row is never read
    sqlite3.connect(A.DB).execute("DELETE FROM group_flags WHERE key='saving_paused'").connection.commit()


def test_held_sqlite_keeps_nothing(tmp_path):
    path = str(tmp_path / "x.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)"); c.execute("INSERT INTO t(v) VALUES('a')"); c.commit(); c.close()
    with open(path, "rb") as f:
        raw = f.read()
    store.hold_writes(True)
    try:
        h = store.connect(path)
        h.execute("INSERT INTO t(v) VALUES('b')"); h.commit()
        assert h.execute("SELECT count(*) FROM t").fetchone()[0] == 1  # commit rolled back
        with h:
            h.execute("UPDATE t SET v='c'")
        h.execute("ALTER TABLE t ADD COLUMN w TEXT")
        h.execute("CREATE TABLE u(x)")
        h.executescript("CREATE TABLE IF NOT EXISTS v(y); INSERT INTO t(v) VALUES('d');")
        h.commit(); h.close()
        with pytest.raises(store.OperationalError):
            store.connect(str(tmp_path / "missing.db"))
        assert not os.path.exists(tmp_path / "missing.db")
    finally:
        store.hold_writes(False)
    with open(path, "rb") as f:
        assert f.read() == raw
    n = store.connect(path)
    n.execute("INSERT INTO t(v) VALUES('e')"); n.commit(); n.close()
    assert sqlite3.connect(path).execute("SELECT v FROM t ORDER BY id").fetchall() == [("a",), ("e",)]
