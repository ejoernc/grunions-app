"""store.py is the one way the app opens a database (Postgres move, PR A). These tests pin what callers rely on, so
the Postgres backend can be held to the same contract later, and keep new code from opening SQLite directly."""
import os
import pathlib
import re
import sqlite3
import tempfile

import pytest

import store

ROOT = pathlib.Path(__file__).resolve().parent


def _file(name="club.db"):
    path = os.path.join(tempfile.mkdtemp(), name)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE members(id INTEGER PRIMARY KEY, email TEXT UNIQUE)")
    c.execute("INSERT INTO members(email) VALUES('a@example.com')")
    c.commit(); c.close()
    return path


def test_rows_read_by_name_and_position():
    d = store.connect(_file())
    r = d.execute("SELECT id, email FROM members").fetchone()
    assert (r["email"], r[1], r.keys()) == ("a@example.com", "a@example.com", ["id", "email"])


def test_errors_are_the_ones_the_app_catches():
    d = store.connect(_file())
    with pytest.raises(store.IntegrityError):
        d.execute("INSERT INTO members(email) VALUES('a@example.com')")
    with pytest.raises(store.OperationalError):
        d.execute("SELECT nope FROM members")
    assert issubclass(store.IntegrityError, store.Error) and issubclass(store.OperationalError, store.Error)


def test_timeout_is_kept(monkeypatch):
    seen = {}
    real = sqlite3.connect
    monkeypatch.setattr(store.sqlite3, "connect", lambda *a, **k: seen.update(k) or real(*a, **k))
    store.connect(_file(), timeout=30)
    assert seen["timeout"] == 30


def test_readonly_reads_never_writes_or_creates():
    path = _file("a club?#1.db")  # characters a file URI has to quote
    d = store.connect_readonly(path)
    assert d.execute("SELECT email FROM members").fetchone()["email"] == "a@example.com"
    with pytest.raises(store.OperationalError):
        d.execute("INSERT INTO members(email) VALUES('b@example.com')")
    missing = os.path.join(tempfile.mkdtemp(), "none.db")
    with pytest.raises(store.OperationalError):
        store.connect_readonly(missing)
    assert not os.path.exists(missing)


def test_readonly_takes_a_relative_path(monkeypatch):
    path = _file()
    monkeypatch.chdir(os.path.dirname(path))
    assert store.connect_readonly("club.db").execute("SELECT COUNT(*) FROM members").fetchone()[0] == 1


@pytest.mark.parametrize("module", ["app.py", "platform_groups.py"])
def test_the_app_opens_databases_only_through_store(module):
    """The Postgres switch changes store.py alone. A direct connect here would keep using the old file. (sqlite3 stays
    imported so open PRs that name its errors still work once merged; the portable-SQL PR removes the import and
    tightens this test to every sqlite3 name.)"""
    assert not re.findall(r"sqlite3\.(?:connect|Row)\b", (ROOT / module).read_text()), "use store.connect in " + module
