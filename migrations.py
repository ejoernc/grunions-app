"""Schema changes that run once per database file, after a backup copy of that file is saved beside it (Slice 0).

init_db's additive checks still run on every open, so a file this runner hasn't reached still opens. New schema changes
go here instead: each one runs once per file, inside one transaction, and is recorded in schema_migrations.

Before the first pending step in a file, the whole file is copied with SQLite's backup API to backups/ in the same
folder (for example /data/backups/grunions-0001_group_flags-20261214T211700Z.db). If the copy can't be made (an error,
or too little disk), nothing runs and the app keeps working on the old schema. If a step fails, it is rolled back and the
steps after it wait; the app keeps working. Either way the reason is logged, and the runner tries again after a restart.

After a new copy is saved, older copies of the same file are cleaned up so they can't fill the disk: the newest copy
from each of that file's last three migrations is kept (KEEP), the copy just made always among them. Only files in that
backups/ folder whose names match the backup pattern for that file are ever deleted.

A step function gets the connection inside an open transaction. It must not commit, and it must be additive: create
tables, add columns, copy data into them. Never drop, rename or rewrite an existing column.
"""
import collections
import datetime
import logging
import os
import re
import shutil
import sqlite3
import threading

import store

LOG = logging.getLogger("regulars.migrations")
BACKUP_DIR = "backups"
MIN_FREE_BYTES = 20 * 1024 * 1024  # headroom kept on the disk after a backup, on top of the backup itself
KEEP = 3  # per file: the newest copy from each of its last three migrations
_COPY = re.compile(r"^(?P<stem>.+)-(?P<label>\d{4}_[a-z0-9_]+)-(?P<stamp>\d{8}T\d{6}Z)\.db$")  # what backup() names a copy

Step = collections.namedtuple("Step", "id about fn")
GROUP = []     # every group's own file, Grunions included
PLATFORM = []  # regulars.db

_lock = threading.Lock()
_seen = set()  # (path, inode): files this process has already run, so it never runs (or backs up) twice


def step(registry, sid, about):
    """Register a schema change. Ids sort in run order (0001_..., 0002_...) and never change once shipped."""
    def add(fn):
        if any(s.id == sid for s in registry):
            raise ValueError("duplicate migration id " + sid)
        registry.append(Step(sid, about, fn))
        registry.sort(key=lambda s: s.id)
        return fn
    return add


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations(
        id TEXT PRIMARY KEY, about TEXT, applied_at TEXT NOT NULL, backup TEXT)""")
    conn.commit()


def applied(conn):
    try:
        return {r[0] for r in conn.execute("SELECT id FROM schema_migrations")}
    except store.OperationalError:  # a file the runner hasn't reached yet
        return set()


def file_of(conn):
    """The connection's main database file, or '' for an in-memory database."""
    row = conn.execute("PRAGMA database_list").fetchone()
    return (row[2] or "") if row else ""


def backup(conn, path, label):
    """Copy the whole file to backups/ beside it and return the copy's path. Raises when the disk is too full."""
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), BACKUP_DIR)
    os.makedirs(folder, exist_ok=True)
    size = os.path.getsize(path)
    free = shutil.disk_usage(folder).free
    if free < size + MIN_FREE_BYTES:
        raise OSError("only %d MB free for a %d MB backup of %s" % (free // 2**20, size // 2**20, path))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stem = os.path.splitext(os.path.basename(path))[0]
    dest = os.path.join(folder, "%s-%s-%s.db" % (stem, label, stamp))
    out = sqlite3.connect(dest)
    try:
        conn.backup(out)
    finally:
        out.close()
    return dest


def prune(path, keep=KEEP, current=None):
    """Delete older backup copies of one file. Keeps the newest copy from each of its last `keep` migrations (by
    label), counting `current`, the copy just made, first so it is never deleted. Retries of the same migration collapse
    to their newest copy. Only regular files in backups/ beside `path` whose names match backup()'s pattern for this
    file are touched. Returns the deleted paths."""
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), BACKUP_DIR)
    stem = os.path.splitext(os.path.basename(path))[0]
    copies = []
    for name in os.listdir(folder):
        m, full = _COPY.match(name), os.path.join(folder, name)
        if m and m.group("stem") == stem and os.path.isfile(full) and not os.path.islink(full):
            copies.append((full == current, m.group("stamp"), name, m.group("label"), full))
    labels, gone = set(), []
    for _, _, _, label, full in sorted(copies, reverse=True):  # the copy just made, then newest first
        if full == current or (label not in labels and len(labels) < keep):
            labels.add(label)
            continue
        try:
            os.remove(full)
            gone.append(full)
        except FileNotFoundError:
            pass
    return gone


def run(conn, registry):
    """Run this file's pending steps once per process. Returns the ids applied now. Never raises."""
    path = file_of(conn)
    try:
        key = (os.path.abspath(path), os.stat(path).st_ino) if path else None
    except OSError:
        key = None
    if key is None or key in _seen:
        return []
    with _lock:
        if key in _seen:
            return []
        _seen.add(key)
        try:
            pending = [s for s in registry if s.id not in applied(conn)]
            if not pending:
                return []
            copy = backup(conn, path, pending[0].id)  # the file exactly as it was, before the runner touches it
            ensure(conn)
        except Exception:
            LOG.exception("Migrations skipped for %s: no backup", path)
            return []
        try:
            gone = prune(path, current=copy)
            if gone:
                LOG.warning("Deleted %d old backups of %s: %s", len(gone), path, ", ".join(map(os.path.basename, gone)))
        except Exception:
            LOG.exception("Couldn't clean up old backups of %s; migrations go ahead", path)
        done = []
        for s in pending:
            try:
                conn.execute("BEGIN IMMEDIATE")
                if s.id not in applied(conn):  # another process may have run it while this one waited
                    s.fn(conn)
                    conn.execute("INSERT INTO schema_migrations(id, about, applied_at, backup) VALUES(?,?,?,?)",
                                 (s.id, s.about, datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), copy))
                    done.append(s.id)
                conn.commit()
            except Exception:
                conn.rollback()
                LOG.exception("Migration %s failed on %s; rolled back. Backup: %s", s.id, path, copy)
                break
        if done:
            LOG.warning("Migrations %s applied to %s. Backup: %s", ", ".join(done), path, copy)
        return done


# ---------- M0 (Slice 0): per-group feature switches ----------

@step(GROUP, "0001_group_flags", "Feature switches for this group")
def _group_flags(conn):
    conn.execute("""CREATE TABLE group_flags(key TEXT PRIMARY KEY, value INTEGER NOT NULL,
        set_at TEXT NOT NULL, set_by TEXT NOT NULL DEFAULT '')""")


@step(PLATFORM, "0001_platform_flags", "Default feature switches for every group")
def _platform_flags(conn):
    conn.execute("""CREATE TABLE platform_flags(key TEXT PRIMARY KEY, value INTEGER NOT NULL,
        set_at TEXT NOT NULL, set_by TEXT NOT NULL DEFAULT '')""")


# ---------- Slice 3: one owner per group ----------

@step(GROUP, "0003_group_owner", "The group's owner (one per group)")
def _group_owner(conn):
    """New table only. The owner starts as the group's first admin still on the roster (the person who started the
    group is its first member); no existing row changes. A group with no admin gets no owner yet."""
    conn.execute("""CREATE TABLE group_owner(id INTEGER PRIMARY KEY CHECK(id=1), member_id INTEGER NOT NULL,
        since TEXT NOT NULL DEFAULT (datetime('now')))""")
    cols = {r[1] for r in conn.execute("PRAGMA table_info(members)")}
    if "is_admin" not in cols:
        return
    gone = "AND removed_at IS NULL" if "removed_at" in cols else ""
    system = "AND COALESCE(role,'')!='system'" if "role" in cols else ""
    conn.execute("INSERT INTO group_owner(id, member_id) SELECT 1, id FROM members WHERE is_admin=1 %s %s "
                 "ORDER BY id LIMIT 1" % (gone, system))
