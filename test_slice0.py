"""Slice 0 safety rails (build plan, Slice 0): schema changes run once per file after a backup (migrations.py),
feature switches per group with a platform default (flags.py), and a copy of live data that proves existing rows
are unchanged (datacopy.py)."""
import datetime
import hashlib
import os
import shutil
import sqlite3
import tempfile

import pytest

D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="slice0.admin@example.com", GRUNIONS_SCHEDULER="0", GRUNIONS_SHEET_SYNC="0", DEV_SHOW_LINKS="0")
for k in ("GRUNIONS_DB", "REGULARS_PLATFORM_DB", "REGULARS_DEMO_GROUPS", "IS_PULL_REQUEST"):
    os.environ.pop(k, None)

import app as A
import datacopy
import flags
import migrations
import platform_groups


# ---------- migrations.py ----------

def _file_db(rows=3):
    path = os.path.join(tempfile.mkdtemp(), "club.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE members(id INTEGER PRIMARY KEY, email TEXT)")
    c.executemany("INSERT INTO members(email) VALUES(?)", [("m%d@example.com" % i,) for i in range(rows)])
    c.commit()
    return path, c


def _backups(path):
    folder = os.path.join(os.path.dirname(path), migrations.BACKUP_DIR)
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def _tables(c):
    return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_steps_run_once_per_file_after_a_backup_of_the_old_file():
    path, c = _file_db()
    reg = []
    migrations.step(reg, "0002_b", "second")(lambda d: d.execute("ALTER TABLE members ADD COLUMN nickname TEXT"))
    migrations.step(reg, "0001_a", "first")(lambda d: d.execute("CREATE TABLE notes(id INTEGER PRIMARY KEY)"))
    assert migrations.run(c, reg) == ["0001_a", "0002_b"]  # in id order, not registration order
    assert "notes" in _tables(c) and "nickname" in [r[1] for r in c.execute("PRAGMA table_info(members)")]
    (copy,) = _backups(path)
    assert copy.startswith("club-0001_a-") and copy.endswith(".db")
    old = sqlite3.connect(os.path.join(os.path.dirname(path), "backups", copy))
    assert "notes" not in _tables(old) and old.execute("SELECT count(*) FROM members").fetchone()[0] == 3  # the file as it was
    recorded = c.execute("SELECT id, backup FROM schema_migrations ORDER BY id").fetchall()
    assert [r[0] for r in recorded] == ["0001_a", "0002_b"] and recorded[0][1].endswith(copy)
    # Same process: nothing more. After a restart: still nothing to run, so no second backup.
    assert migrations.run(c, reg) == []
    migrations._seen.clear()
    assert migrations.run(sqlite3.connect(path), reg) == [] and len(_backups(path)) == 1


def test_a_failed_step_rolls_back_and_the_steps_after_it_wait():
    path, c = _file_db()
    reg = []
    migrations.step(reg, "0001_ok", "ok")(lambda d: d.execute("CREATE TABLE ok_table(id INTEGER)"))

    def broken(d):
        d.execute("CREATE TABLE half_done(id INTEGER)")
        raise RuntimeError("boom")
    migrations.step(reg, "0002_broken", "broken")(broken)
    migrations.step(reg, "0003_later", "later")(lambda d: d.execute("CREATE TABLE later_table(id INTEGER)"))
    assert migrations.run(c, reg) == ["0001_ok"]  # no exception reaches the app
    assert "ok_table" in _tables(c) and "half_done" not in _tables(c) and "later_table" not in _tables(c)
    assert [r[0] for r in c.execute("SELECT id FROM schema_migrations")] == ["0001_ok"]
    assert c.execute("SELECT count(*) FROM members").fetchone()[0] == 3


def test_no_backup_means_no_change(monkeypatch):
    path, c = _file_db()
    reg = []
    migrations.step(reg, "0001_a", "a")(lambda d: d.execute("CREATE TABLE notes(id INTEGER)"))
    monkeypatch.setattr(migrations.shutil, "disk_usage", lambda p: shutil._ntuple_diskusage(1, 1, 1024))
    assert migrations.run(c, reg) == []
    assert "notes" not in _tables(c) and _backups(path) == []
    assert "schema_migrations" not in _tables(c)


def test_duplicate_ids_are_refused_and_memory_databases_are_left_alone():
    reg = []
    migrations.step(reg, "0001_a", "a")(lambda d: None)
    with pytest.raises(ValueError):
        migrations.step(reg, "0001_a", "again")(lambda d: None)
    assert migrations.run(sqlite3.connect(":memory:"), reg) == []


def _copy(folder, name):
    os.makedirs(folder, exist_ok=True)
    full = os.path.join(folder, name)
    sqlite3.connect(full).close()
    return full


def test_prune_keeps_the_newest_copy_from_each_of_the_last_three_migrations():
    root = tempfile.mkdtemp()
    path, folder = os.path.join(root, "club-a.db"), os.path.join(root, migrations.BACKUP_DIR)
    names = ["club-a-0001_a-20260101T000000Z.db",
             "club-a-0002_b-20260201T000000Z.db", "club-a-0002_b-20260202T000000Z.db",  # a retried migration
             "club-a-0003_c-20260301T000000Z.db", "club-a-0004_d-20260401T000000Z.db"]
    for n in names:
        _copy(folder, n)
    others = [_copy(folder, "club-0001_a-20260101T000000Z.db"),  # another file's copy (a shorter name)
              _copy(folder, "club-a-notes.db"), _copy(folder, "club-a-0001_a-20260101T000000Z.db-journal"),
              _copy(root, "club-a-0001_a-20250101T000000Z.db")]  # same pattern, but not in backups/
    gone = migrations.prune(path)
    assert sorted(map(os.path.basename, gone)) == ["club-a-0001_a-20260101T000000Z.db", "club-a-0002_b-20260201T000000Z.db"]
    assert sorted(os.listdir(folder)) == sorted(["club-a-0002_b-20260202T000000Z.db", "club-a-0003_c-20260301T000000Z.db",
                                                  "club-a-0004_d-20260401T000000Z.db"] + [os.path.basename(o) for o in others[:3]])
    assert all(os.path.exists(o) for o in others)
    assert migrations.prune(path) == []  # nothing more to do


def test_prune_never_deletes_the_copy_just_made():
    root = tempfile.mkdtemp()
    path, folder = os.path.join(root, "club.db"), os.path.join(root, migrations.BACKUP_DIR)
    for n in ("club-0002_b-20260201T000000Z.db", "club-0003_c-20260301T000000Z.db", "club-0004_d-20260401T000000Z.db"):
        _copy(folder, n)
    current = _copy(folder, "club-0001_a-20250101T000000Z.db")  # an older stamp, as after a clock change
    assert [os.path.basename(g) for g in migrations.prune(path, current=current)] == ["club-0002_b-20260201T000000Z.db"]
    assert os.path.exists(current) and len(os.listdir(folder)) == 3


def test_each_migration_run_cleans_up_older_backups_of_that_file(monkeypatch):
    path, c = _file_db()
    c.close()
    reg, ticks = [], iter(range(10**6))

    class Clock(datetime.datetime):  # a minute later on every call, so each copy gets its own stamp
        @classmethod
        def now(cls, tz=None):
            return datetime.datetime(2026, 1, 1, tzinfo=tz) + datetime.timedelta(minutes=next(ticks))
    monkeypatch.setattr(migrations.datetime, "datetime", Clock)
    for i in range(1, 6):  # five releases, each with one new step, each after a restart
        migrations.step(reg, "%04d_s%d" % (i, i), "step")(lambda d, i=i: d.execute("CREATE TABLE t%d(id INTEGER)" % i))
        migrations._seen.clear()
        conn = sqlite3.connect(path)
        assert migrations.run(conn, reg) == ["%04d_s%d" % (i, i)]
        conn.close()
    assert [n.split("-")[1] for n in _backups(path)] == ["0003_s3", "0004_s4", "0005_s5"]
    newest = sqlite3.connect(os.path.join(os.path.dirname(path), "backups", _backups(path)[-1]))
    assert "t4" in _tables(newest) and "t5" not in _tables(newest)  # the copy from just before the last step


def test_a_failed_cleanup_never_stops_the_migration(monkeypatch):
    path, c = _file_db()
    reg = []
    migrations.step(reg, "0001_a", "a")(lambda d: d.execute("CREATE TABLE notes(id INTEGER)"))

    def broken(*a, **k):
        raise OSError("read-only folder")
    monkeypatch.setattr(migrations, "prune", broken)
    assert migrations.run(c, reg) == ["0001_a"] and len(_backups(path)) == 1


def test_the_app_runs_m0_on_every_file_it_opens():
    with A.app.test_request_context():
        A.db(); A.pf()
    g = sqlite3.connect(A.DB)
    p = sqlite3.connect(A.PLATFORM_DB)
    assert [r[0] for r in g.execute("SELECT id FROM schema_migrations ORDER BY id")] == [s.id for s in migrations.GROUP]
    assert [r[0] for r in p.execute("SELECT id FROM schema_migrations ORDER BY id")] == [s.id for s in migrations.PLATFORM]
    assert {"group_flags"} <= _tables(g) and {"platform_flags"} <= _tables(p)
    assert any(n.startswith("grunions-0001_group_flags-") for n in _backups(A.DB))
    assert any(n.startswith("regulars-0001_platform_flags-") for n in _backups(A.PLATFORM_DB))


# ---------- flags.py ----------

def _member(path, email):
    c = sqlite3.connect(path)
    c.execute("INSERT INTO members(first, last, email, joined) VALUES('Sam', 'Tester', ?, 1)", (email,))
    c.commit()
    return c.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]


def _as(mid, group=None):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
        if group:
            s["group"] = group
    return c


def _set(path, table, key, on):
    c = sqlite3.connect(path)
    if on is None:
        flags.clear(c, table, key)
    else:
        flags.put(c, table, key, on, "test")
    c.close()


def _discover_open(client):
    r = client.get("/discover")
    return not (r.status_code in (301, 302) and r.headers["Location"].endswith("/practices"))


def test_a_switch_reads_the_group_then_the_platform_then_the_code():
    with A.app.test_request_context():
        A.db(); A.pf()
    mid = _member(A.DB, "switch.member@example.com")
    member = _as(mid)
    assert not _discover_open(member)  # SHOW_DISCOVER is False in code
    _set(A.PLATFORM_DB, "platform_flags", "show_discover", True)
    assert _discover_open(member)  # platform default on
    _set(A.DB, "group_flags", "show_discover", False)
    assert not _discover_open(member)  # Grunions' own setting wins
    _set(A.DB, "group_flags", "show_discover", None); _set(A.PLATFORM_DB, "platform_flags", "show_discover", None)
    old, A.SHOW_DISCOVER = A.SHOW_DISCOVER, True
    try:
        assert _discover_open(member)  # nothing stored: the value in code
    finally:
        A.SHOW_DISCOVER = old


def test_one_group_can_be_on_while_another_is_off():
    with A.app.test_request_context():
        p = A.pf()
        os.makedirs(A.GROUPS_DIR, exist_ok=True)
        platform_groups.add_group(p, "Night Owls", os.path.join(A.GROUPS_DIR, "night-owls.db"), "Volleyball", "Oakland", "", True, "sun", "night-owls")
        A.open_group_db("night-owls").close()
    owls_db = os.path.join(A.GROUPS_DIR, "night-owls.db")
    owl = _as(_member(owls_db, "owl@example.com"), "night-owls")
    grunion = _as(_member(A.DB, "grunion@example.com"))
    _set(A.DB, "group_flags", "show_discover", True)
    try:
        assert _discover_open(grunion) and not _discover_open(owl)
    finally:
        _set(A.DB, "group_flags", "show_discover", None)


def test_templates_read_switches_too_and_unknown_keys_fail_loudly():
    with A.app.test_request_context():
        A.db()
        tpl = A.app.jinja_env.from_string("{{ feature_on('show_interest_check') }}")
        assert tpl.render() == "False"
    _set(A.DB, "group_flags", "show_interest_check", True)
    try:
        with A.app.test_request_context():
            assert tpl.render() == "True"
    finally:
        _set(A.DB, "group_flags", "show_interest_check", None)
    with A.app.test_request_context(), pytest.raises(KeyError):
        A.feature_on("show_everything_forever")
    for key, (const, _) in flags.SWITCHES.items():
        assert isinstance(getattr(A, const), bool), key  # every switch has its value in code


# ---------- datacopy.py ----------

def _file_hashes(root):
    return {rel: hashlib.sha256(open(os.path.join(root, rel), "rb").read()).hexdigest() for rel in datacopy.db_files(root)}


@pytest.fixture(scope="module")
def snap():
    """A snapshot of this test's data folder: Grunions, regulars.db, a group this code has opened, and an older group
    file this code has never opened (as every live file is before Slice 0 ships)."""
    with A.app.test_request_context():
        A.db(); p = A.pf()
        os.makedirs(A.GROUPS_DIR, exist_ok=True)
        if not platform_groups.get(p, "copy-club"):
            platform_groups.add_group(p, "Copy Club", os.path.join(A.GROUPS_DIR, "copy-club.db"), "Dodgeball", "Reno", "", True, "sun", "copy-club")
        A.open_group_db("copy-club").close()
        if not platform_groups.get(p, "old-club"):
            platform_groups.add_group(p, "Old Club", os.path.join(A.GROUPS_DIR, "old-club.db"), "Kickball", "Reno", "", True, "sun", "old-club")
            run, migrations.run = migrations.run, lambda conn, registry: []  # opened only by code from before Slice 0
            try:
                A.open_group_db("old-club").close()
            finally:
                migrations.run = run
    _member(os.path.join(A.GROUPS_DIR, "copy-club.db"), "copy@example.com")
    _member(os.path.join(A.GROUPS_DIR, "old-club.db"), "old@example.com")
    before = _file_hashes(D)
    out = os.path.join(tempfile.mkdtemp(), "snap")
    datacopy.snapshot(D, out)
    assert _file_hashes(D) == before  # reading live files never writes them
    return out


def test_snapshot_copies_every_database_and_skips_backups(snap):
    files = datacopy.db_files(snap)
    assert {"grunions.db", "regulars.db", os.path.join("groups", "copy-club.db")} <= set(files)
    assert not any("backups" in f for f in files)
    with pytest.raises(SystemExit):
        datacopy.snapshot(D, os.path.join(D, "inside"))  # never inside the data folder
    with pytest.raises(SystemExit):
        datacopy.snapshot(D, snap)  # never over an earlier snapshot


def test_restore_points_every_group_row_inside_the_copy(snap):
    dest = os.path.join(tempfile.mkdtemp(), "work")
    datacopy.restore(snap, dest)
    rows = sqlite3.connect(os.path.join(dest, "regulars.db")).execute("SELECT slug, db_file FROM groups").fetchall()
    assert rows and all(path.startswith(dest + os.sep) for _, path in rows), rows
    env = open(os.path.join(dest, "copy.env")).read()
    assert "DATA_DIR=%s" % dest in env and "GRUNIONS_SCHEDULER=0" in env and "SMTP_HOST=\n" in env
    with pytest.raises(SystemExit):
        datacopy.restore(snap, dest)


def test_compare_fails_on_a_changed_or_missing_row_and_lists_additions(snap):
    import json
    manifest = json.load(open(os.path.join(snap, datacopy.MANIFEST)))
    work = os.path.join(tempfile.mkdtemp(), "c")
    datacopy.restore(snap, work)
    # restore points the group rows at the copy's own files: that reads as unchanged...
    assert datacopy.compare(manifest, work) == {"changed": [], "missing": [], "added": [], "new": []}
    # ...but a row that points anywhere else (here, back at the source folder) is a change
    plat = sqlite3.connect(os.path.join(work, "regulars.db"))
    plat.execute("UPDATE groups SET db_file=? WHERE slug='copy-club'", (os.path.join(manifest["source"], "groups", "copy-club.db"),))
    plat.commit()
    assert datacopy.compare(manifest, work)["changed"] == ["regulars.db › groups: existing rows differ in db_file"]
    datacopy._repoint(work)
    club = sqlite3.connect(os.path.join(work, "groups", "copy-club.db"))
    club.execute("INSERT INTO members(first, last, email, joined) VALUES('New', 'Person', 'new@example.com', 1)")
    club.execute("CREATE TABLE extra(id INTEGER)")
    club.commit()
    r = datacopy.compare(manifest, work)
    assert not r["changed"] and r["added"] == ["groups/copy-club.db › members: 1 new rows"] and r["new"] == ["groups/copy-club.db › extra"]
    club.execute("UPDATE members SET email='changed@example.com' WHERE email='copy@example.com'"); club.commit()
    assert datacopy.compare(manifest, work)["changed"] == ["groups/copy-club.db › members: existing rows differ in email"]
    club.execute("DELETE FROM members WHERE email='new@example.com'"); club.execute("DELETE FROM members WHERE email='changed@example.com'"); club.commit()
    assert "rows, was" in datacopy.compare(manifest, work)["changed"][0]
    os.remove(os.path.join(work, "regulars.db"))
    assert "regulars.db" in datacopy.compare(manifest, work)["missing"]


def test_rehearse_opens_the_copy_with_this_code_and_every_row_is_unchanged(snap, capfd):
    keep = os.path.join(tempfile.mkdtemp(), "rehearsed")
    assert datacopy.rehearse(snap, keep) is True
    out = capfd.readouterr().out  # the app runs in its own process
    groups = sqlite3.connect(os.path.join(snap, "regulars.db")).execute("SELECT count(*) FROM groups").fetchone()[0]
    assert "Every existing row is unchanged." in out and "Opened regulars.db and %d group files" % groups in out
    # The older file got its backup and M0 in the copy; the snapshot itself is untouched.
    old = os.path.join(keep, "groups", "old-club.db")
    assert [r[0] for r in sqlite3.connect(old).execute("SELECT id FROM schema_migrations ORDER BY id")] == [s.id for s in migrations.GROUP]
    (copy,) = _backups(old)
    assert "schema_migrations" not in _tables(sqlite3.connect(os.path.join(keep, "groups", "backups", copy)))
    assert "schema_migrations" not in _tables(sqlite3.connect(os.path.join(snap, "groups", "old-club.db")))


def test_flags_command_sets_and_lists_switches_on_a_copy(snap, capsys):
    dest = os.path.join(tempfile.mkdtemp(), "work")
    datacopy.restore(snap, dest)
    flags.main(["--data-dir", dest, "set", "copy-club", "show_discover", "on"])
    flags.main(["--data-dir", dest, "set", "platform", "show_find_team", "off"])
    flags.main(["--data-dir", dest, "list"])
    out = capsys.readouterr().out
    table = {l.split()[0]: l.split()[1:] for l in out.splitlines() if l.startswith(("switch ", "show_"))}
    cols = ["platform"] + table["switch"][1:]
    discover, find = dict(zip(cols, table["show_discover"])), dict(zip(cols, table["show_find_team"]))
    assert discover["copy-club"] == "on" and discover["grunions"] == "-" and discover["platform"] == "-"
    assert find["platform"] == "off" and find["copy-club"] == "-"
    with pytest.raises(SystemExit):
        flags.main(["--data-dir", dest, "set", "nobody", "show_discover", "on"])
