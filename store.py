"""The one way the app opens a database (Postgres move, PR A).

Today every database is a SQLite file: Grunions' file, one file per group under groups/, and regulars.db for the
platform. The app opens them only through this module and names database errors only through it, so the move to one
Postgres database (a schema per group, see the plan "Regulars: move to one Postgres database") changes this module
instead of every caller.

app.py and platform_groups.py still import sqlite3, only so open pull requests written before this module that catch
sqlite3.OperationalError keep working once merged (the classes are the same objects). New code uses store.*; the
portable-SQL change removes those imports.

Tools that work on the files themselves stay on sqlite3 on purpose: migrations.py (file backups), datacopy.py
(snapshots), flags.py (a shell command next to the data) and the seed and reset scripts.
"""
import os
import sqlite3
import urllib.parse

# Rows read by name or by position: row["email"], row[0], row.keys().
Row = sqlite3.Row

# Errors the app catches. Catch these, never a driver's own classes.
Error = sqlite3.Error
OperationalError = sqlite3.OperationalError  # a missing table or column, a locked database
IntegrityError = sqlite3.IntegrityError  # a UNIQUE, NOT NULL or primary key rule refused the row


def connect(path, timeout=5.0):
    """A read-write connection to the database at path. Rows come back as Row. Nothing is created or migrated
    beyond what SQLite does when it opens a file; callers run init_db or the platform setup themselves."""
    conn = sqlite3.connect(path, timeout=timeout)
    conn.row_factory = Row
    return conn


def connect_readonly(path):
    """A read-only connection. It never creates the file and never writes, so it is safe on another group's
    database or while the app is running."""
    conn = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path), safe="/:"), uri=True)
    conn.row_factory = Row
    return conn
