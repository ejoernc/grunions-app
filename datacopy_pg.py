"""The move between the SQLite files and Postgres, with proof (Postgres move, D-156). datacopy.py's to-postgres,
back-to-sqlite and postgres-rehearsal commands run these; the plan "Regulars: move to one Postgres database" says when.

to_postgres copies a snapshot (datacopy.py snapshot) into one schema per file (store.schema_for). It checks every
stored value against its Postgres type before it writes anything, copies every file in one transaction, and commits
only when each table's row count and checksum match the snapshot and each id column continues past its highest id.
A failure anywhere leaves Postgres exactly as it was.

back_to_sqlite is the way back after saves on Postgres: it writes each schema into a new SQLite file built from a
template file's own CREATE statements, and proves every table the same way. It never writes to the template or to
the data folder; swapping the new files in is a separate, deliberate step.

The report holds counts and checksums only, never a stored value, so it can be pasted anywhere.

A checksum covers every row of a table as a set: each row is encoded with its values' types (integer, real, text,
bytes, null), the encoded rows are sorted, and SHA-256 runs over them. The same function runs on both sides, so it
doesn't depend on either database's row order or collation.
"""
import hashlib
import os
import re
import sqlite3
import time

import psycopg
from psycopg import sql as pgsql

import store
import store_pg

# The kind of value each Postgres type holds, and the SQLite storage classes that may sit in such a column.
_KIND = {"bigint": "i", "double precision": "f", 'text COLLATE "C"': "t", "bytea": "b"}
_ALLOWED = {"i": ("integer",), "f": ("real", "integer"), "t": ("text",), "b": ("blob",)}
_TYPE_NAME = {"i": "bigint", "f": "double precision", "t": "text", "b": "bytea"}


def _q(name):
    return store_pg._quote(name)


def sqlite_tables(conn):
    return [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def kinds(conn, table):
    """[(column, kind)] in the table's column order, from its declared SQLite types (the same mapping the schema
    uses)."""
    return [(c[1], _KIND[store_pg._pg_type(c[2], table, c[1])]) for c in conn.execute("PRAGMA table_info(%s)" % _q(table))]


def type_problems(conn, table):
    """Values Postgres couldn't hold as they are: another storage class than the column's type (SQLite lets text sit
    in an INTEGER column), or text with a NUL character. Nothing is converted; each problem is listed for a person."""
    out = []
    for col, kind in kinds(conn, table):
        bad = conn.execute('SELECT typeof(%s), count(*) FROM %s WHERE %s IS NOT NULL GROUP BY 1' % (_q(col), _q(table), _q(col))).fetchall()
        bad = [(t, n) for t, n in bad if t not in _ALLOWED[kind]]
        if bad:
            out.append("%s.%s is %s but holds %s" % (table, col, _TYPE_NAME[kind], ", ".join("%d %s" % (n, t) for t, n in bad)))
        if kind == "t":
            n = conn.execute("SELECT count(*) FROM %s WHERE typeof(%s)='text' AND instr(%s, char(0)) > 0"
                             % (_q(table), _q(col), _q(col))).fetchone()[0]
            if n:
                out.append("%s.%s has %d text values with a NUL character, which Postgres can't store" % (table, col, n))
    return out


def _encode(value, kind):
    if value is None:
        return b"n"
    if kind == "i":
        body = b"%d" % value
    elif kind == "f":
        body = float(value).hex().encode()
    elif kind == "t":
        body = value.encode("utf-8")
    else:
        body = bytes(value)
    return kind.encode() + b"%d:" % len(body) + body


def proof(rows, column_kinds):
    """(row count, sha256) over a table's rows as a set, typed by column_kinds. Both sides use this."""
    encoded = sorted(b"".join(_encode(v, k) for v, (_, k) in zip(row, column_kinds)) for row in rows)
    h = hashlib.sha256()
    for row in encoded:
        h.update(b"%d:" % len(row) + row)
    return len(encoded), h.hexdigest()


def _sqlite_proof(conn, table, column_kinds):
    cols = ", ".join(_q(c) for c, _ in column_kinds)
    return proof(conn.execute("SELECT %s FROM %s" % (cols, _q(table))), column_kinds)


def _pg_proof(cur, schema, table, column_kinds):
    cols = pgsql.SQL(", ").join(pgsql.Identifier(c) for c, _ in column_kinds)
    cur.execute(pgsql.SQL("SELECT {} FROM {}.{}").format(cols, pgsql.Identifier(schema), pgsql.Identifier(table)))
    return proof(cur.fetchall(), column_kinds)


def _identity(cur, schema, table):
    row = cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                      "AND is_identity='YES'", (schema, table)).fetchone()
    return row[0] if row else None


def _next_id(cur, schema, table, column):
    seq = cur.execute("SELECT pg_get_serial_sequence(%s, %s)", ("%s.%s" % (_q(schema), _q(table)), column)).fetchone()[0]
    last, called = cur.execute(pgsql.SQL("SELECT last_value, is_called FROM {}").format(pgsql.SQL(seq))).fetchone()
    return seq, last + 1 if called else last


def _schema_exists(cur, schema):
    return cur.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s", (schema,)).fetchone() is not None


def not_copied(folder, files):
    """{"trigger": [names], "view": [names]} across the files: SQLite objects the move doesn't rebuild in Postgres."""
    import datacopy
    out = {}
    for rel, _ in files:
        src = datacopy._ro(os.path.join(folder, rel))
        try:
            for kind, name in src.execute("SELECT type, name FROM sqlite_master WHERE type IN ('trigger', 'view') ORDER BY name"):
                if name not in out.setdefault(kind, []):
                    out[kind].append(name)
        finally:
            src.close()
    return out


def plan(folder, prefix=""):
    """[(file relative to folder, schema)] for every database file. prefix names throwaway schemas for a rehearsal."""
    import datacopy
    if prefix and not re.fullmatch(r"[a-z][a-z0-9_]{0,20}_", prefix):
        raise ValueError("a schema prefix is lowercase letters, digits and _, ending in _ (for example rehearsal_)")
    out = [(rel, prefix + store.schema_for(rel)) for rel in datacopy.db_files(folder)]
    for _, schema in out:
        if not store._SCHEMA_NAME.match(schema):
            raise ValueError("schema name too long: %s" % schema)
    if len({s for _, s in out}) != len(out):
        raise ValueError("two files would share a schema: %s" % ", ".join(sorted(s for _, s in out)))
    return out


class Report:
    """What the move did, as counts and checksums. lines are printed as they come."""

    def __init__(self, out=print):
        self.out, self.ok, self.started = out, True, time.monotonic()

    def line(self, text):
        self.out(text)

    def fail(self, text):
        self.ok = False
        self.out("STOPPED: " + text)

    def seconds(self):
        return time.monotonic() - self.started


def to_postgres(snap, url, prefix="", replace=False, report=None):
    """Copy the snapshot at snap into Postgres at url and prove it. Returns True when every check passed and the copy
    was committed. replace drops schemas that already exist, and only for a rehearsal (a prefix)."""
    import datacopy
    import json
    r = report or Report()
    if replace and not prefix:
        raise ValueError("replace drops schemas, so it only works with a rehearsal prefix")
    manifest_path = os.path.join(snap, datacopy.MANIFEST)
    if not os.path.exists(manifest_path):
        r.fail("%s is not a snapshot (no %s)" % (snap, datacopy.MANIFEST))
        return False
    manifest = json.load(open(manifest_path))
    if datacopy.fingerprint(snap, home=manifest["source"]) != manifest["files"]:
        r.fail("the snapshot no longer matches the manifest written when it was taken")
        return False
    files = plan(snap, prefix)

    # 1. Types, for every file, before anything is written.
    problems = []
    for rel, _ in files:
        src = datacopy._ro(os.path.join(snap, rel))
        try:
            for table in sqlite_tables(src):
                try:
                    store_pg.table_ddl(src, table)
                except ValueError as e:
                    problems.append("%s: %s" % (rel, e))
                    continue
                problems += ["%s: %s" % (rel, p) for p in type_problems(src, table)]
        finally:
            src.close()
    if problems:
        r.fail("%d values or tables can't move as they are; nothing was written:" % len(problems))
        for p in problems:
            r.line("  " + p)
        return False
    r.line("Types: every stored value fits its Postgres column (%d files)." % len(files))
    for kind, names in sorted(not_copied(snap, files).items()):
        r.line("Not copied: %d %ss (%s). Postgres needs its own version before the app runs on it."
               % (len(names), kind, ", ".join(names)))

    # 2. Copy and prove, all files in one transaction.
    with psycopg.connect(url, autocommit=False) as pg:
        cur = pg.cursor()
        try:
            for rel, schema in files:
                if not _copy_file(cur, os.path.join(snap, rel), rel, schema, replace, r):
                    pg.rollback()
                    r.line("Nothing was committed; Postgres is as it was.")
                    return False
            pg.commit()
        except BaseException:
            pg.rollback()
            raise
    r.line("Committed %d schemas in %.1f s. Every table matches the snapshot." % (len(files), r.seconds()))
    return True


def _copy_file(cur, path, rel, schema, replace, r):
    src = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        if _schema_exists(cur, schema):
            if not replace:
                r.fail("schema %s already exists in Postgres. The move only fills new schemas." % schema)
                return False
            cur.execute(pgsql.SQL("DROP SCHEMA {} CASCADE").format(pgsql.Identifier(schema)))
        cur.execute(pgsql.SQL("CREATE SCHEMA {}").format(pgsql.Identifier(schema)))
        cur.execute("SELECT set_config('search_path', %s, true)", (pgsql.Identifier(schema).as_string(cur),))
        tables, rows, digests = sqlite_tables(src), 0, hashlib.sha256()
        for table in tables:
            for statement in store_pg.table_ddl(src, table):
                cur.execute(statement)
        for table in tables:
            ck = kinds(src, table)
            cols = pgsql.SQL(", ").join(pgsql.Identifier(c) for c, _ in ck)
            with cur.copy(pgsql.SQL("COPY {} ({}) FROM STDIN").format(pgsql.Identifier(table), cols)) as copy:
                for row in src.execute("SELECT %s FROM %s" % (", ".join(_q(c) for c, _ in ck), _q(table))):
                    copy.write_row(row)
            want, got = _sqlite_proof(src, table, ck), _pg_proof(cur, schema, table, ck)
            if want != got:
                r.fail("%s › %s: %d rows, checksum %s in the snapshot; %d rows, checksum %s in Postgres"
                       % (rel, table, want[0], want[1][:12], got[0], got[1][:12]))
                return False
            column = _identity(cur, schema, table)
            if column:
                top = src.execute("SELECT max(%s) FROM %s" % (_q(column), _q(table))).fetchone()[0] or 0
                seq, _ = _next_id(cur, schema, table, column)
                cur.execute("SELECT setval(%s, %s, false)", (seq, top + 1))
                if _next_id(cur, schema, table, column)[1] <= top:
                    r.fail("%s › %s: the next %s isn't above %d" % (rel, table, column, top))
                    return False
            rows += want[0]
            digests.update(("%s %d %s\n" % (table, want[0], want[1])).encode())
        r.line("%-28s %-30s %3d tables %8d rows  checksum %s  same" % (rel, schema, len(tables), rows, digests.hexdigest()[:16]))
        return True
    finally:
        src.close()


def back_to_sqlite(url, template, out, prefix="", report=None):
    """Write every schema into new SQLite files under out, built from the template folder's own CREATE statements,
    and prove each table against Postgres. Returns True when every file matches. Writes only under out."""
    import datacopy
    r = report or Report()
    out = os.path.abspath(out)
    if datacopy._inside(out, template):
        r.fail("put the new files outside %s" % template)
        return False
    if os.path.exists(out) and os.listdir(out):
        r.fail("%s already has files in it. Pick a new folder." % out)
        return False
    files = plan(template, prefix)
    with psycopg.connect(url, autocommit=False) as pg:
        cur = pg.cursor()
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")  # one consistent view of every schema
        try:
            for rel, schema in files:
                if not _write_file(cur, os.path.join(template, rel), os.path.join(out, rel), rel, schema, r):
                    return False
        finally:
            pg.rollback()
    r.line("Wrote %d files to %s in %.1f s. Every table matches Postgres." % (len(files), out, r.seconds()))
    return True


def _write_file(cur, template_path, dest, rel, schema, r):
    tpl = sqlite3.connect("file:%s?mode=ro" % template_path, uri=True)
    try:
        if not _schema_exists(cur, schema):
            r.fail("%s: no schema %s in Postgres" % (rel, schema))
            return False
        tables = sqlite_tables(tpl)
        pg_cols = {}
        for t, c in cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema=%s "
                                "ORDER BY table_name, ordinal_position", (schema,)).fetchall():
            pg_cols.setdefault(t, []).append(c)
        extra = sorted(set(pg_cols) - set(tables))
        extra += ["%s.%s" % (t, c) for t in tables for c in pg_cols.get(t, []) if c not in [k for k, _ in kinds(tpl, t)]]
        missing = [t for t in tables if t not in pg_cols]
        missing += ["%s.%s" % (t, c) for t in tables if t in pg_cols for c, _ in kinds(tpl, t) if c not in pg_cols[t]]
        if extra or missing:
            r.fail("%s: Postgres and the template differ. Only in Postgres: %s. Only in the template: %s."
                   % (rel, ", ".join(extra) or "nothing", ", ".join(missing) or "nothing"))
            return False
        ddl = tpl.execute("SELECT type, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
                          "ORDER BY type <> 'table', rowid").fetchall()
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        new = sqlite3.connect(dest)
        try:
            for kind, statement in ddl:
                if kind in ("table", "index"):
                    new.execute(statement)
            rows, digests = 0, hashlib.sha256()
            for table in tables:
                ck = kinds(tpl, table)
                cols = pgsql.SQL(", ").join(pgsql.Identifier(c) for c, _ in ck)
                cur.execute(pgsql.SQL("SELECT {} FROM {}.{}").format(cols, pgsql.Identifier(schema), pgsql.Identifier(table)))
                new.executemany("INSERT INTO %s (%s) VALUES (%s)" % (_q(table), ", ".join(_q(c) for c, _ in ck), ", ".join("?" * len(ck))),
                                cur.fetchall())
                new.commit()
                want, got = _pg_proof(cur, schema, table, ck), _sqlite_proof(new, table, ck)
                if want != got:
                    r.fail("%s › %s: %d rows, checksum %s in Postgres; %d rows, checksum %s in the new file"
                           % (rel, table, want[0], want[1][:12], got[0], got[1][:12]))
                    return False
                rows += want[0]
                digests.update(("%s %d %s\n" % (table, want[0], want[1])).encode())
            for kind, statement in ddl:  # after the rows, so a trigger can't add or change one while they're copied
                if kind not in ("table", "index"):
                    new.execute(statement)
            new.commit()
        finally:
            new.close()
        r.line("%-28s %-30s %3d tables %8d rows  checksum %s  same" % (rel, schema, len(tables), rows, digests.hexdigest()[:16]))
        return True
    finally:
        tpl.close()


def drop_rehearsal(url, folder, prefix):
    """Drop a rehearsal's schemas (only prefixed ones). Returns their names."""
    if not prefix:
        raise ValueError("only a rehearsal's prefixed schemas are dropped")
    dropped = []
    with psycopg.connect(url, autocommit=False) as pg:
        cur = pg.cursor()
        for _, schema in plan(folder, prefix):
            if _schema_exists(cur, schema):
                cur.execute(pgsql.SQL("DROP SCHEMA {} CASCADE").format(pgsql.Identifier(schema)))
                dropped.append(schema)
        pg.commit()
    return dropped
