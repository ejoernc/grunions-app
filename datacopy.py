"""A copy of live data to test on, and the proof that a change leaves existing rows alone (Slice 0).

    snapshot  Copy every database under a data folder (Grunions' file, regulars.db, groups/*.db) without writing to it.
              Sources are opened read-only and copied with SQLite's backup API, so the copy is consistent while the
              app runs. A manifest of every table's columns, row count and checksum is saved with it.
    restore   Copy a snapshot to a working folder and point regulars.db's group rows at the copied files. The stored
              paths are absolute (/data/groups/<slug>.db); without this, the app on the copy would open live files.
    compare   Check a folder against a snapshot's manifest: every table that existed keeps its rows, in order, with the
              same values in the columns it had. New tables, new columns and new rows are listed, not failed.
    rehearse  restore + open every file the way the app does (init_db and the migrations in migrations.py) + compare.
              The app runs in a separate process with a clean environment: the copy as DATA_DIR, no mail settings, no
              scheduler. Exits 1 if any existing row changed.

The move to Postgres (D-156; datacopy_pg.py does the work and says how it proves it):

    to-postgres         Copy a snapshot into one Postgres schema per file, in one transaction that commits only when
                        every table's rows match the snapshot. DATABASE_URL names the database.
    back-to-sqlite      The way back after saves on Postgres: write every schema into new SQLite files under --out,
                        built from --template's own CREATE statements, each table proven against Postgres.
    postgres-rehearsal  The whole round trip on throwaway schemas: snapshot, to-postgres, back-to-sqlite, then drop
                        the schemas and delete the copies. Prints counts, checksums and how long each step took.

Taking a snapshot on Render (from the service's Shell tab):

    python datacopy.py snapshot --data-dir /data --out /tmp/regulars-copy
    tar czf /tmp/regulars-copy.tar.gz -C /tmp regulars-copy

Then, on your computer, after downloading and unpacking it:

    python datacopy.py rehearse regulars-copy             # does this branch's code leave every row alone?
    python datacopy.py restore regulars-copy ~/regulars-test   # a copy to run the app on (see the copy.env it writes)

The snapshot holds members' personal data. Keep it off shared folders and delete it when the slice ships.
"""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

MANIFEST = "manifest.json"
SKIP_DIRS = {"backups", "uploads"}


def db_files(root):
    """Database files under a data folder, as paths relative to it: top level and groups/, never backups/."""
    out = []
    for folder in ("", "groups"):
        here = os.path.join(root, folder)
        if not os.path.isdir(here):
            continue
        for name in sorted(os.listdir(here)):
            if name.endswith(".db") and os.path.isfile(os.path.join(here, name)):
                out.append(os.path.join(folder, name) if folder else name)
    return out


def _ro(path):
    return sqlite3.connect("file:%s?mode=ro" % path.replace("?", "%3f").replace("#", "%23"), uri=True)


def _inside(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def _tables(conn):
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def _columns(conn, table):
    return [r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)]


def _has_rowid(conn, table):
    try:
        conn.execute('SELECT rowid FROM "%s" LIMIT 1' % table)
        return True
    except sqlite3.OperationalError:
        return False


def _rooted(root, rel, table, columns):
    """regulars.db keeps each group's file as an absolute path (/data/groups/<slug>.db). Read a path inside the data
    folder relative to it, so a copy whose rows restore pointed at its own files matches the snapshot it came from, and
    a row that still points anywhere else differs. None for every other table."""
    if rel != "regulars.db" or table != "groups" or "db_file" not in columns:
        return None
    i, base = columns.index("db_file"), os.path.realpath(root)

    def fix(row):
        if isinstance(row[i], str) and _inside(row[i], base):
            row = row[:i] + (os.path.relpath(os.path.realpath(row[i]), base),) + row[i + 1:]
        return row
    return fix


def table_print(conn, table, columns, limit=None, fix=None):
    """(rows, sha256) over the given columns, in rowid order (or every column's order for WITHOUT ROWID tables)."""
    cols = ", ".join('"%s"' % c for c in columns)
    order = "rowid" if _has_rowid(conn, table) else ", ".join(str(i + 1) for i in range(len(columns)))
    sql = 'SELECT %s FROM "%s" ORDER BY %s' % (cols, table, order)
    if limit is not None:
        sql += " LIMIT %d" % limit
    h, n = hashlib.sha256(), 0
    for row in conn.execute(sql):
        row = tuple(row)
        h.update(repr(fix(row) if fix else row).encode())
        n += 1
    return n, h.hexdigest()


def fingerprint(root, home=None):
    """Every table's columns, row count and checksums. home is the data folder the stored group paths refer to (root
    by default; the live folder when fingerprinting a fresh snapshot)."""
    home, out = home or root, {}
    for rel in db_files(root):
        conn = _ro(os.path.join(root, rel))
        try:
            out[rel] = {}
            for t in _tables(conn):
                cols = _columns(conn, t)
                n, digest = table_print(conn, t, cols, fix=_rooted(home, rel, t, cols))
                out[rel][t] = {"columns": cols, "rows": n, "sha256": digest,
                               "by_column": {c: table_print(conn, t, [c], fix=_rooted(home, rel, t, [c]))[1] for c in cols}}
        finally:
            conn.close()
    return out


def snapshot(data_dir, out):
    if not os.path.isdir(data_dir):
        sys.exit("No data folder at %s" % data_dir)
    if _inside(out, data_dir):
        sys.exit("Put the snapshot outside the data folder (for example /tmp/regulars-copy).")
    if os.path.exists(out) and os.listdir(out):
        sys.exit("%s already has files in it. Pick a new folder." % out)
    files = db_files(data_dir)
    if not files:
        sys.exit("No database files in %s" % data_dir)
    for rel in files:
        dest = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        src, dst = _ro(os.path.join(data_dir, rel)), sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            src.close(); dst.close()
    manifest = {"source": os.path.realpath(data_dir), "files": fingerprint(out, home=data_dir)}
    with open(os.path.join(out, MANIFEST), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    rows = sum(t["rows"] for tables in manifest["files"].values() for t in tables.values())
    print("Copied %d files (%d rows) to %s" % (len(files), rows, out))
    return manifest


def _repoint(dest):
    """Point every group row in the copy's regulars.db at a file inside the copy. Returns [(slug, old, new)]."""
    platform = os.path.join(dest, "regulars.db")
    if not os.path.exists(platform):
        return []
    conn, moved = sqlite3.connect(platform), []
    try:
        for slug, old in conn.execute("SELECT slug, db_file FROM groups").fetchall():
            name = os.path.basename(old or "")
            new = os.path.join(dest, name) if os.path.exists(os.path.join(dest, name)) else os.path.join(dest, "groups", name)
            if old != new:
                conn.execute("UPDATE groups SET db_file=? WHERE slug=?", (new, slug))
                moved.append((slug, old, new))
        conn.commit()
        outside = [r[0] for r in conn.execute("SELECT db_file FROM groups") if not _inside(r[0], dest)]
    finally:
        conn.close()
    if outside:
        sys.exit("Stopped: the copy still points outside itself: %s" % ", ".join(outside))
    return moved


def restore(snap, dest):
    if not os.path.exists(os.path.join(snap, MANIFEST)):
        sys.exit("%s is not a snapshot (no %s)" % (snap, MANIFEST))
    dest = os.path.abspath(dest)
    if os.path.exists(dest):
        sys.exit("%s already exists. Pick a new folder." % dest)
    shutil.copytree(snap, dest)
    moved = _repoint(dest)
    missing = [new for _, _, new in moved if not os.path.exists(new)]
    with open(os.path.join(dest, "copy.env"), "w") as f:
        f.write("# Run the app on this copy: set -a; . %s; set +a; python app.py\n" % os.path.join(dest, "copy.env"))
        f.write("# No scheduler and no mail settings, so the copy never emails or notifies real members.\n")
        f.write("DATA_DIR=%s\nGRUNIONS_SCHEDULER=0\nSMTP_HOST=\nSMTP_USER=\nSMTP_PASSWORD=\nGOOGLE_SA_JSON=\nVAPID_PRIVATE_KEY=\n" % dest)
    print("Restored %s to %s; %d group rows now point inside the copy." % (snap, dest, len(moved)))
    for path in missing:
        print("  Not in the snapshot (the app will start it empty): %s" % path)
    return moved


def compare(manifest, root):
    """{'changed': [...], 'missing': [...], 'added': [...], 'new': [...]} against a snapshot's manifest."""
    report = {"changed": [], "missing": [], "added": [], "new": []}
    for rel, tables in sorted(manifest["files"].items()):
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            report["missing"].append(rel)
            continue
        conn = _ro(path)
        try:
            now = set(_tables(conn))
            for t, before in sorted(tables.items()):
                where = "%s › %s" % (rel, t)
                if t not in now:
                    report["missing"].append(where)
                    continue
                cols = _columns(conn, t)
                gone = [c for c in before["columns"] if c not in cols]
                if gone:
                    report["changed"].append("%s: columns gone: %s" % (where, ", ".join(gone)))
                    continue
                n, digest = table_print(conn, t, before["columns"], before["rows"], _rooted(root, rel, t, before["columns"]))
                if n != before["rows"]:
                    report["changed"].append("%s: %d rows, was %d" % (where, n, before["rows"]))
                    continue
                if digest != before["sha256"]:
                    cols_changed = [c for c in before["columns"] if table_print(conn, t, [c], n, _rooted(root, rel, t, [c]))[1] != before.get("by_column", {}).get(c)]
                    report["changed"].append("%s: existing rows differ in %s" % (where, ", ".join(cols_changed) or "row order"))
                    continue
                total = conn.execute('SELECT count(*) FROM "%s"' % t).fetchone()[0]
                extra_cols = [c for c in cols if c not in before["columns"]]
                if total > before["rows"] or extra_cols:
                    report["added"].append("%s: %s" % (where, ", ".join(filter(None, [
                        "%d new rows" % (total - before["rows"]) if total > before["rows"] else "",
                        "new columns " + ", ".join(extra_cols) if extra_cols else ""]))))
            report["new"] += ["%s › %s" % (rel, t) for t in sorted(now - set(tables))]
        finally:
            conn.close()
    return report


def print_report(report):
    for kind, title in (("changed", "CHANGED (fails)"), ("missing", "MISSING (fails)"), ("added", "Added to existing tables"), ("new", "New tables")):
        if report[kind]:
            print("%s:" % title)
            for line in report[kind]:
                print("  " + line)
    ok = not report["changed"] and not report["missing"]
    print("Every existing row is unchanged." if ok else "Existing data changed. Don't ship this.")
    return ok


_OPEN_ALL = """
import app
with app.app.test_request_context():
    p = app.pf()
    slugs = [r["slug"] for r in app.platform_groups.all_groups(p)] or [app.DEFAULT_GROUP]
    for slug in slugs:
        app.open_group_db(slug).close()
    print("Opened regulars.db and %d group files with the code in %s." % (len(slugs), app.__file__))
"""


def rehearse(snap, keep=None, app_dir=None):
    """Open a restored copy with this branch's code and prove every existing row is unchanged. Returns True if so."""
    work = os.path.abspath(keep or os.path.join(tempfile.mkdtemp(prefix="regulars-rehearse-"), "data"))
    restore(snap, work)
    here = os.path.abspath(app_dir or os.path.dirname(os.path.abspath(__file__)))
    env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "TZ": os.environ.get("TZ", "America/Los_Angeles"),
           "DATA_DIR": work, "GRUNIONS_SCHEDULER": "0", "SECRET_KEY": "rehearsal"}
    if subprocess.run([sys.executable, "-c", _OPEN_ALL], cwd=here, env=env).returncode:
        print("The app couldn't open the copy (see the error above). Copy kept at %s" % work)
        return False
    ok = print_report(compare(json.load(open(os.path.join(snap, MANIFEST))), work))
    print("Copy kept at %s" % work)
    return ok


REHEARSAL_PREFIX = "rehearsal_"


def postgres_rehearsal(data_dir, url):
    """The move, end to end, on throwaway schemas: snapshot the data folder (read-only), copy it into rehearsal_
    schemas, write those back into new SQLite files, and prove every table at each step. Then drop the schemas and
    delete both copies, whatever happened. Returns True when every check passed."""
    import time
    import datacopy_pg
    work = tempfile.mkdtemp(prefix="regulars-pg-rehearsal-")
    snap, back = os.path.join(work, "snapshot"), os.path.join(work, "back")
    timings, ok = [], False
    try:
        for name, step in (("Snapshot", lambda: snapshot(data_dir, snap) is not None),
                           ("To Postgres", lambda: datacopy_pg.to_postgres(snap, url, REHEARSAL_PREFIX, replace=True)),
                           ("Back to SQLite", lambda: datacopy_pg.back_to_sqlite(url, snap, back, REHEARSAL_PREFIX))):
            print("== %s" % name)
            started = time.monotonic()
            done = step()
            timings.append((name, time.monotonic() - started))
            if not done:
                break
        else:
            ok = True
    finally:
        try:
            dropped = datacopy_pg.drop_rehearsal(url, snap, REHEARSAL_PREFIX) if os.path.isdir(snap) else []
            print("Dropped %d rehearsal schemas." % len(dropped))
        finally:
            shutil.rmtree(work, ignore_errors=True)
            print("Deleted the copies in %s." % work)
    print("Timings: " + ", ".join("%s %.1f s" % t for t in timings))
    print("Rehearsal passed: the copy and the way back both match, table for table." if ok else "Rehearsal failed. See STOPPED above.")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot", help="copy every database under a data folder, read-only")
    s.add_argument("--data-dir", required=True); s.add_argument("--out", required=True)
    r = sub.add_parser("restore", help="copy a snapshot to a folder the app can run on")
    r.add_argument("snapshot"); r.add_argument("dest")
    c = sub.add_parser("compare", help="check a folder against a snapshot's manifest")
    c.add_argument("snapshot"); c.add_argument("folder")
    h = sub.add_parser("rehearse", help="open a copy with this code and check every existing row")
    h.add_argument("snapshot"); h.add_argument("--keep", help="folder to keep the opened copy in")
    h.add_argument("--app-dir", help="open with another checkout's code (for example main's), to see what it changes")
    url = dict(default=os.environ.get("DATABASE_URL"), help="the Postgres database (default: DATABASE_URL)")
    p = sub.add_parser("to-postgres", help="copy a snapshot into Postgres and prove every table")
    p.add_argument("snapshot"); p.add_argument("--database-url", **url)
    p.add_argument("--schema-prefix", default="", help="throwaway schemas for a rehearsal, for example rehearsal_")
    p.add_argument("--replace", action="store_true", help="drop prefixed schemas that already exist (rehearsals only)")
    b = sub.add_parser("back-to-sqlite", help="write every schema into new SQLite files and prove every table")
    b.add_argument("--template", required=True, help="a folder of database files whose CREATE statements to use")
    b.add_argument("--out", required=True); b.add_argument("--database-url", **url); b.add_argument("--schema-prefix", default="")
    q = sub.add_parser("postgres-rehearsal", help="snapshot, copy to throwaway schemas and back, prove, clean up")
    q.add_argument("--data-dir", required=True); q.add_argument("--database-url", **url)
    a = ap.parse_args(argv)
    if a.cmd in ("to-postgres", "back-to-sqlite", "postgres-rehearsal") and not a.database_url:
        sys.exit("Set DATABASE_URL or pass --database-url.")
    if a.cmd == "to-postgres":
        import datacopy_pg
        sys.exit(0 if datacopy_pg.to_postgres(a.snapshot, a.database_url, a.schema_prefix, a.replace) else 1)
    if a.cmd == "back-to-sqlite":
        import datacopy_pg
        sys.exit(0 if datacopy_pg.back_to_sqlite(a.database_url, a.template, a.out, a.schema_prefix) else 1)
    if a.cmd == "postgres-rehearsal":
        sys.exit(0 if postgres_rehearsal(a.data_dir, a.database_url) else 1)
    if a.cmd == "snapshot":
        snapshot(a.data_dir, a.out)
    elif a.cmd == "restore":
        restore(a.snapshot, a.dest)
    elif a.cmd == "compare":
        sys.exit(0 if print_report(compare(json.load(open(os.path.join(a.snapshot, MANIFEST))), a.folder)) else 1)
    else:
        sys.exit(0 if rehearse(a.snapshot, a.keep, a.app_dir) else 1)


if __name__ == "__main__":
    main()
