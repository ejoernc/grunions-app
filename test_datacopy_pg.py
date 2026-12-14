"""The move to Postgres and back (Postgres move, PR C): datacopy.py to-postgres, back-to-sqlite and
postgres-rehearsal, run on app-made demo data with no member data. What datacopy_pg.py promises: nothing is written
when a value can't move as it is; every table's rows match or nothing is committed; ids continue past the highest one;
the way back rebuilds each file from its own CREATE statements and matches Postgres table for table.

Needs a throwaway Postgres in REGULARS_TEST_PG (the Postgres workflow provides one); skips without it, unless
REGULARS_REQUIRE_PG is set."""
import json
import os
import shutil
import sqlite3
import tempfile
import uuid

import pytest

PG = os.environ.get("REGULARS_TEST_PG")
if not PG and os.environ.get("REGULARS_REQUIRE_PG"):
    raise RuntimeError("REGULARS_REQUIRE_PG is set but REGULARS_TEST_PG is empty")
pytestmark = pytest.mark.skipif(not PG, reason="no test Postgres (set REGULARS_TEST_PG)")

D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="move.admin@example.com", GRUNIONS_SCHEDULER="0", GRUNIONS_SHEET_SYNC="0",
                  DEV_SHOW_LINKS="0")
for k in ("GRUNIONS_DB", "REGULARS_PLATFORM_DB", "REGULARS_DEMO_GROUPS", "IS_PULL_REQUEST", "REGULARS_DB", "DATABASE_URL"):
    os.environ.pop(k, None)

import app as A  # noqa: E402
import datacopy  # noqa: E402
import platform_groups  # noqa: E402

if PG:
    import psycopg  # noqa: E402
    import datacopy_pg  # noqa: E402

ODD = [  # values that trip a careless copy: big and negative ints, exact floats, NULLs, unicode, ? and %, bytes
    (1, 9007199254740993, 0.1, "Zoë 🏊 ? 50%", b"\x00\xffraw", None),
    (2, -1, 1e300, "", b"", "not null"),
    (3, None, None, None, None, None),
    (3, None, None, None, None, None),  # a duplicate row, in a table without a key
]


@pytest.fixture(scope="module")
def data():
    """A data folder the app made: Grunions, regulars.db, one more group, and a table of odd values in that group."""
    with A.app.test_request_context():
        A.db(); p = A.pf()
        os.makedirs(A.GROUPS_DIR, exist_ok=True)
        if not platform_groups.get(p, "move-club"):
            platform_groups.add_group(p, "Move Club", os.path.join(A.GROUPS_DIR, "move-club.db"), "Kickball", "Reno", "", True, "sun", "move-club")
        A.open_group_db("move-club").close()
    c = sqlite3.connect(os.path.join(A.GROUPS_DIR, "move-club.db"))
    c.execute("CREATE TABLE IF NOT EXISTS odd(n INTEGER, big INTEGER, x REAL, t TEXT, b BLOB, nn TEXT)")
    if not c.execute("SELECT count(*) FROM odd").fetchone()[0]:
        c.executemany("INSERT INTO odd VALUES (?,?,?,?,?,?)", ODD)
        for i in range(5):
            c.execute("INSERT INTO members(first, last, email) VALUES (?, ?, ?)", ("Demo", str(i), "demo%d@example.invalid" % i))
        c.execute("DELETE FROM members WHERE email='demo4@example.invalid'")  # the highest id is gone; ids still continue
    c.commit(); c.close()
    return D


def _snap(folder):
    out = os.path.join(tempfile.mkdtemp(), "snap")
    datacopy.snapshot(folder, out)
    return out


@pytest.fixture
def prefix():
    p = "t%s_" % uuid.uuid4().hex[:8]
    yield p
    with psycopg.connect(PG, autocommit=True) as pg:
        for (s,) in pg.execute("SELECT nspname FROM pg_namespace WHERE nspname LIKE %s", (p + "%",)).fetchall():
            pg.execute('DROP SCHEMA "%s" CASCADE' % s)


def _schemas(p):
    with psycopg.connect(PG) as pg:
        return sorted(r[0] for r in pg.execute("SELECT nspname FROM pg_namespace WHERE nspname LIKE %s", (p + "%",)))


def _lines():
    out = []
    return out, datacopy_pg.Report(out.append)


def test_a_snapshot_moves_and_comes_back_table_for_table(data, prefix):
    snap = _snap(data)
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=r) is True, out
    assert _schemas(prefix) == sorted(prefix + s for s in ("g_grunions", "g_move_club", "platform"))
    with psycopg.connect(PG) as pg:
        rows = pg.execute('SELECT n, big, x, t, b, nn FROM "%sg_move_club".odd ORDER BY n, t NULLS LAST' % prefix).fetchall()
        assert [tuple(bytes(v) if isinstance(v, memoryview) else v for v in row) for row in rows] == ODD
        top = sqlite3.connect(os.path.join(snap, "groups", "move-club.db")).execute("SELECT max(id) FROM members").fetchone()[0]
        new = pg.execute('INSERT INTO "%sg_move_club".members(first, last, email) VALUES (%%s, %%s, %%s) RETURNING id' % prefix,
                         ("New", "Row", "new@example.invalid")).fetchone()[0]
        pg.rollback()
    assert new == top + 1  # the copy's ids continue past the highest one
    # The report holds counts and checksums, never a stored value.
    text = "\n".join(out)
    assert "Zoë" not in text and "demo0@" not in text and "Every table matches the snapshot" in text

    back = os.path.join(tempfile.mkdtemp(), "back")
    out2, r2 = _lines()
    assert datacopy_pg.back_to_sqlite(PG, snap, back, prefix, report=r2) is True, out2
    # Same per-file checksum both ways, and the new files hold exactly the snapshot's rows.
    assert [l.split("checksum")[1] for l in out if "checksum" in l] == [l.split("checksum")[1] for l in out2 if "checksum" in l]
    a, b = sqlite3.connect(os.path.join(snap, "groups", "move-club.db")), sqlite3.connect(os.path.join(back, "groups", "move-club.db"))
    assert sorted(a.execute("SELECT * FROM odd"), key=repr) == sorted(b.execute("SELECT * FROM odd"), key=repr)
    assert a.execute("SELECT * FROM members ORDER BY id").fetchall() == b.execute("SELECT * FROM members ORDER BY id").fetchall()
    schema_of = lambda c: sorted(c.execute("SELECT type, name, sql FROM sqlite_master"))
    assert schema_of(a) == schema_of(b)  # tables, indexes and triggers, as the template had them


def test_a_value_postgres_cant_hold_stops_before_anything_is_written(data, prefix):
    snap = _snap(data)
    c = sqlite3.connect(os.path.join(snap, "groups", "move-club.db"))
    c.execute("INSERT INTO odd(n, t) VALUES ('seven', 'a' || char(0) || 'b')")  # text in INTEGER, and a NUL
    c.commit(); c.close()
    json_path = os.path.join(snap, datacopy.MANIFEST)  # re-sign the snapshot, as if it had been taken this way
    m = json.load(open(json_path)); m["files"] = datacopy.fingerprint(snap, home=m["source"]); json.dump(m, open(json_path, "w"))
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=r) is False
    text = "\n".join(out)
    assert "odd.n is bigint but holds 1 text" in text and "odd.t has 1 text values with a NUL" in text
    assert _schemas(prefix) == []


def test_any_mismatch_commits_nothing_for_any_file(data, prefix, monkeypatch):
    snap = _snap(data)
    real, calls = datacopy_pg._pg_proof, []

    def lying(cur, schema, table, ck):
        n, digest = real(cur, schema, table, ck)
        calls.append(schema)
        return (n, "0" * 64) if schema.endswith("platform") and table == "groups" else (n, digest)
    monkeypatch.setattr(datacopy_pg, "_pg_proof", lying)
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=r) is False
    assert any("regulars.db › groups" in l for l in out) and "Nothing was committed" in out[-1]
    assert prefix + "g_grunions" in calls and _schemas(prefix) == []  # Grunions was copied first, and rolled back too


def test_a_changed_snapshot_or_an_existing_schema_is_refused(data, prefix):
    snap = _snap(data)
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=r) is True
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=r) is False  # never over a schema that's there
    assert "already exists" in out[-2]
    assert datacopy_pg.to_postgres(snap, PG, prefix, replace=True, report=_lines()[1]) is True  # a rehearsal may redo
    with pytest.raises(ValueError):
        datacopy_pg.to_postgres(snap, PG, "", replace=True)  # replace is for throwaway schemas only
    with pytest.raises(ValueError):
        datacopy_pg.plan(snap, "Bad-Prefix")
    c = sqlite3.connect(os.path.join(snap, "regulars.db"))
    c.execute("UPDATE groups SET name = name || '!'"); c.commit(); c.close()
    out, r = _lines()
    assert datacopy_pg.to_postgres(snap, PG, prefix, replace=True, report=r) is False
    assert "no longer matches" in out[0]


def test_the_way_back_stops_when_postgres_has_columns_the_template_lacks(data, prefix):
    snap = _snap(data)
    assert datacopy_pg.to_postgres(snap, PG, prefix, report=_lines()[1]) is True
    with psycopg.connect(PG, autocommit=True) as pg:
        pg.execute('ALTER TABLE "%sg_move_club".odd ADD COLUMN later text' % prefix)
    out, r = _lines()
    back = os.path.join(tempfile.mkdtemp(), "back")
    assert datacopy_pg.back_to_sqlite(PG, snap, back, prefix, report=r) is False
    assert "Only in Postgres: odd.later" in "\n".join(out)
    assert datacopy_pg.back_to_sqlite(PG, snap, os.path.join(snap, "inside"), prefix, report=_lines()[1]) is False


def test_the_rehearsal_runs_the_round_trip_and_leaves_nothing_behind(data, capsys):
    before = set(os.listdir(tempfile.gettempdir()))
    assert datacopy.postgres_rehearsal(data, PG) is True
    text = capsys.readouterr().out
    assert "Rehearsal passed" in text and "Timings: Snapshot" in text
    assert _schemas(datacopy.REHEARSAL_PREFIX) == []
    assert not [n for n in set(os.listdir(tempfile.gettempdir())) - before if n.startswith("regulars-pg-rehearsal-")]


def test_the_command_line_needs_a_database(data, monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as e:
        datacopy.main(["postgres-rehearsal", "--data-dir", data, "--database-url", ""])
    assert "DATABASE_URL" in str(e.value)
