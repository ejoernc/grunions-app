"""Slice 1, M2 and M3: associations with typed fields, and every member's insurance record copied into them.
No app import, so this runs on its own: python -m pytest -q test_slice1_records.py"""
import os
import re
import sqlite3
import subprocess
import tempfile

import migrations
import platform_groups
import records

HERE = os.path.dirname(os.path.abspath(__file__))
MEMBER_COLS = """CREATE TABLE members(id INTEGER PRIMARY KEY, email TEXT, usawp_status TEXT DEFAULT 'unknown', usawp_raw TEXT,
    usawp_number TEXT, usawp_valid_until TEXT, usawp_verified_by TEXT, usawp_verified_at TEXT, membership_type TEXT,
    legal_gender TEXT)"""
EXTERNAL = """CREATE TABLE external_memberships(member_id INTEGER NOT NULL, body TEXT NOT NULL, number TEXT NOT NULL DEFAULT '',
    membership_type TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'unknown', valid_from TEXT NOT NULL DEFAULT '',
    valid_until TEXT NOT NULL DEFAULT '', verified_by TEXT NOT NULL DEFAULT '', verified_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY(member_id, body))"""
BODIES = "CREATE TABLE governing_bodies(id INTEGER PRIMARY KEY, name TEXT NOT NULL, short TEXT NOT NULL DEFAULT '')"

# Shapes live rows really take: leading zeros, spaces, verified with and without a checker, expired, pending, unknown.
PEOPLE = [
    ("verified", "1234567", "2027-08-31", "Ana Kim · Grunions", "2026-11-02T10:00:00", "Athlete", "female"),
    ("verified", "0042001", "2026-01-31", "", "", "Coach", "male"),
    ("expired", "  889900 ", "2025-08-31", "Board", "2025-01-01", "Athlete Gold", None),
    ("pending", "5551212", None, None, None, None, None),
    ("unknown", None, None, None, None, None, "female"),  # no record: nothing to copy
    (None, "77", None, None, None, "Referee", None),
]


def _group_file():
    path = os.path.join(tempfile.mkdtemp(), "group.db")
    c = sqlite3.connect(path)
    c.executescript(MEMBER_COLS + ";" + EXTERNAL + ";" + BODIES)
    c.executemany("""INSERT INTO members(email, usawp_status, usawp_number, usawp_valid_until, usawp_verified_by,
        usawp_verified_at, membership_type, legal_gender) VALUES(?,?,?,?,?,?,?,?)""",
                  [("p%d@example.com" % i,) + row for i, row in enumerate(PEOPLE)])
    c.execute("""INSERT INTO external_memberships VALUES(5, 'usms', '04-ABC', 'Annual', 'verified', '2026-01-01',
        '2026-12-31', 'Bo', '2026-02-01')""")
    c.execute("INSERT INTO external_memberships(member_id, body, number) VALUES(1, 'usawp', 'ignored-columns-win')")
    c.executemany("INSERT INTO governing_bodies(name, short) VALUES(?,?)",
                  [("USA Water Polo", "USAWP"), ("  us masters swimming ", ""), ("USA Volleyball", "USAV")])
    c.commit()
    return path, c


def _snapshot(c):
    return {t: c.execute("SELECT * FROM %s ORDER BY rowid" % t).fetchall()
            for t in ("members", "external_memberships")}


def test_every_existing_number_reads_back_unchanged():
    path, c = _group_file()
    before = _snapshot(c)
    assert "0002_association_records" in migrations.run(c, migrations.GROUP)
    assert _snapshot(c) == before  # source rows untouched
    for mid, (status, number, until, by, at, mtype, sex) in enumerate(PEOPLE, start=1):
        rec = records.record(c, mid, "usawp")
        if status in ("unknown",) and not number:
            assert rec is None
            continue
        assert rec["values"]["number"] == (number or "")  # byte for byte, spaces and zeros included
        assert rec["values"]["expires"] == (until or "")
        assert rec["values"]["type"] == (mtype or "") and rec["values"]["sex"] == (sex or "")
        assert (rec["status"], rec["checked_by"], rec["checked_at"]) == (status or "unknown", by or "", at or "")
    usms = records.record(c, 5, "usms")
    assert usms["values"] == {"number": "04-ABC", "type": "Annual", "starts": "2026-01-01", "expires": "2026-12-31"}
    assert (usms["status"], usms["checked_by"]) == ("verified", "Bo")
    assert records.record(c, 1, "usawp")["values"]["number"] == "1234567"  # the members columns win for USA Water Polo


def test_group_bodies_are_matched_by_name_and_the_rest_left_for_the_platform():
    path, c = _group_file()
    migrations.run(c, migrations.GROUP)
    assert c.execute("SELECT name, association FROM governing_bodies ORDER BY id").fetchall() == [
        ("USA Water Polo", "usawp"), ("  us masters swimming ", "usms"), ("USA Volleyball", "")]


def test_typed_rows_follow_every_later_write_to_the_old_columns():
    path, c = _group_file()
    migrations.run(c, migrations.GROUP)
    c.execute("UPDATE members SET usawp_number='9999999', usawp_status='verified' WHERE id=4")
    c.execute("UPDATE members SET legal_gender='male' WHERE id=1")
    c.execute("UPDATE members SET usawp_number='123456' WHERE id=5")  # a first number starts a record
    c.execute("INSERT INTO members(email, usawp_number) VALUES('new@example.com', '3141592')")
    c.execute("UPDATE external_memberships SET valid_until='2027-12-31' WHERE member_id=5 AND body='usms'")
    assert records.record(c, 4, "usawp")["values"]["number"] == "9999999" and records.record(c, 4, "usawp")["status"] == "verified"
    assert records.record(c, 1, "usawp")["values"]["sex"] == "male"
    assert records.record(c, 5, "usawp")["values"]["number"] == "123456"
    assert records.record(c, 7, "usawp")["values"]["number"] == "3141592"
    assert records.record(c, 5, "usms")["values"]["expires"] == "2027-12-31"
    c.execute("DELETE FROM members WHERE id=7")
    assert records.record(c, 7, "usawp") is None


def test_a_hand_check_writes_the_old_columns_too():
    path, c = _group_file()
    migrations.run(c, migrations.GROUP)
    records.save_check(c, 4, "usawp", {"number": "5551212", "type": "Athlete", "expires": "2027-06-30", "sex": "female"},
                       "verified", "Ana Kim", "2026-12-14")
    row = c.execute("""SELECT usawp_status, usawp_number, usawp_valid_until, usawp_verified_by, usawp_verified_at,
        membership_type, legal_gender FROM members WHERE id=4""").fetchone()
    assert row == ("verified", "5551212", "2027-06-30", "Ana Kim", "2026-12-14", "Athlete", "female")
    assert records.record(c, 4, "usawp")["values"]["expires"] == "2027-06-30"
    records.save_check(c, 3, "usms", {"number": "77-1", "expires": "2027-01-31"}, "verified", "Ana Kim", "2026-12-14")
    assert c.execute("SELECT number, valid_until, verified_by FROM external_memberships WHERE member_id=3 AND body='usms'"
                     ).fetchone() == ("77-1", "2027-01-31", "Ana Kim")
    assert records.record(c, 3, "usms")["values"]["number"] == "77-1"


def test_platform_gets_the_catalog_and_requests_for_unmatched_group_bodies():
    path, c = _group_file()
    c.close()
    pf = os.path.join(tempfile.mkdtemp(), "regulars.db")
    x = sqlite3.connect(pf)
    x.executescript(platform_groups.SCHEMA)
    x.execute("INSERT INTO groups(slug, name, db_file) VALUES('vb', 'Eastside Rec', ?)", (path,))
    x.execute("INSERT INTO groups(slug, name, db_file) VALUES('gone', 'Gone', '/nowhere/missing.db')")
    x.commit(); x.close()
    conn = platform_groups.connect(pf)
    assert [r[0] for r in conn.execute("SELECT slug FROM associations ORDER BY slug")] == ["usawp", "usms"]
    assert [f["key"] for f in records.fields(conn, "usawp")] == ["number", "type", "expires", "sex"]
    assert {f["kind"] for f in records.fields(conn, "usawp")} <= set(records.KINDS)
    assert [tuple(r) for r in conn.execute("SELECT group_slug, name FROM association_requests")] == [("vb", "USA Volleyball")]
    assert sqlite3.connect(path).execute("SELECT count(*) FROM governing_bodies").fetchone()[0] == 3  # read, not written


def test_no_automatic_lookup_code_anywhere():
    """Decision: insurance is checked by hand. Nothing in the app may fetch or scrape an association's records."""
    sources = [f for f in os.listdir(HERE) if f.endswith(".py") and not f.startswith("test_")]
    lookup = re.compile(r"(urlopen|requests\.(get|post)|httpx|fetch\()[^\n]*(sport80|usawp|usawaterpolo|usavolleyball|usms|association)", re.I)
    for name in sources:
        text = open(os.path.join(HERE, name), encoding="utf-8").read()
        assert not lookup.search(text), name
        assert "def usawp_lookup" not in text and "def lookup_membership" not in text, name
