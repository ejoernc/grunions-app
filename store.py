"""The one way the app opens a database (Postgres move, D-156).

Every database is a SQLite file today: Grunions' file, one file per group under groups/, and regulars.db for the
platform. The app opens them only through this module and names database errors only through it, so the move to one
Postgres database (a schema per group, see the plan "Regulars: move to one Postgres database") changes this module
instead of every caller.

REGULARS_DB picks the backend: "sqlite" (the default, and what production runs) or "postgres", which also needs
DATABASE_URL. Postgres is not ready for the app yet: the app's SQL still uses SQLite-only forms until the
portable-SQL change, so nothing should set REGULARS_DB=postgres before then. Under Postgres each file becomes a schema
in the one database (schema_for), and store_pg.py keeps SQLite's behaviour that the app relies on: `?` placeholders,
rows read by name or position, a failed statement that doesn't undo the rest of the transaction, and reads outside a
transaction that always see the latest data.

app.py and platform_groups.py still import sqlite3, only so open pull requests written before this module that catch
sqlite3.OperationalError keep working once merged. New code uses store.*; the portable-SQL change removes those imports.

Tools that work on the files themselves stay on sqlite3 on purpose: migrations.py (file backups), datacopy.py
(snapshots), flags.py (a shell command next to the data) and the seed and reset scripts.
"""
import os
import re
import sqlite3
import urllib.parse

BACKENDS = ("sqlite", "postgres")

# Rows read by name or by position: row["email"], row[0], row.keys(). Under Postgres, rows are store_pg.Row, which
# reads the same way; a connection ignores row_factory being set to this.
Row = sqlite3.Row

# Errors the app catches, for either backend. Catch these, never a driver's own classes. Under Postgres, store_pg
# raises subclasses of these (with the Postgres error attached as __cause__), so one `except` covers both backends.
Error = sqlite3.Error
OperationalError = sqlite3.OperationalError  # a missing table or column, bad SQL, a locked or unreachable database
IntegrityError = sqlite3.IntegrityError  # a UNIQUE, NOT NULL, CHECK or primary key rule refused the row

PLATFORM_FILE, PLATFORM_SCHEMA = "regulars", "platform"
_SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def backend():
    """'sqlite' or 'postgres', from REGULARS_DB. Read on every open, so tests and tools can switch it."""
    name = (os.environ.get("REGULARS_DB") or "sqlite").strip().lower()
    if name not in BACKENDS:
        raise RuntimeError("REGULARS_DB must be one of %s, not %r" % (", ".join(BACKENDS), name))
    return name


def schema_for(path):
    """The Postgres schema that holds what the SQLite file at path holds: regulars.db is `platform`, and any other
    file is g_ plus its name (grunions.db is g_grunions, groups/long-beach.db is g_long_beach). Group slugs use only
    a-z, 0-9 and hyphens, so two groups never share a schema. The copy uses this too, so they always agree."""
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    name = PLATFORM_SCHEMA if stem == PLATFORM_FILE else "g_" + re.sub(r"[^a-z0-9]", "_", stem)
    if not _SCHEMA_NAME.match(name):
        raise ValueError("no schema name for %r" % path)
    return name


def connect(path, timeout=5.0):
    """A read-write connection to the database at path. Rows come back as Row. A missing database is created empty,
    as SQLite creates a missing file; callers run init_db or the platform setup themselves. timeout is how long a
    write waits for another writer before an OperationalError."""
    if backend() == "postgres":
        import store_pg
        return store_pg.connect(schema_for(path), timeout=timeout)
    conn = sqlite3.connect(path, timeout=timeout)
    conn.row_factory = Row
    return conn


def connect_readonly(path):
    """A read-only connection. It never creates the database and never writes, so it is safe on another group's
    database or while the app is running. A missing database is an OperationalError."""
    if backend() == "postgres":
        import store_pg
        return store_pg.connect(schema_for(path), readonly=True)
    conn = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path), safe="/:"), uri=True)
    conn.row_factory = Row
    return conn
