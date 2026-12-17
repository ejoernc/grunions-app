"""Postgres for store.py (Postgres move, D-156). Off unless REGULARS_DB=postgres; never imported otherwise.

One database, one schema per SQLite file (store.schema_for). A Connection behaves like the sqlite3 connection the app
already uses, so callers don't change:

- `?` placeholders. A literal % needs no escaping.
- Rows read by name (any case) or by position, with keys(); dict(row) works.
- Transactions start where Python's sqlite3 starts them: at the first INSERT, UPDATE, DELETE or REPLACE, or at an
  explicit BEGIN. Reads outside a transaction run on their own and always see the latest committed data; nothing
  holds an old snapshot open between requests.
- A statement that fails inside a transaction undoes only itself (each runs under a savepoint), as in SQLite, so
  `try: ALTER TABLE ... except store.OperationalError: pass` and similar patterns keep the rest of the transaction.
- close() rolls back anything uncommitted, as sqlite3 does, and hands the connection back to a shared pool.
- The write wait (timeout) becomes Postgres' lock_timeout.
- Errors are the sqlite3 classes the app already catches (store.OperationalError and the rest): a constraint is an
  IntegrityError; bad SQL, a missing table or column, a lock timeout or a lost connection is an OperationalError. The
  Postgres error is kept as __cause__, with its SQLSTATE on .sqlstate.
- COUNT and SUM of whole numbers come back as int, AVG and other fractions as float, as in SQLite (Postgres would
  return Decimal).

What doesn't carry over is the SQL itself: INSERT OR IGNORE, PRAGMA, lastrowid and the other SQLite-only forms are
the portable-SQL change. Reading lastrowid here raises, so a caller can't silently get None for an id.

build_schema() makes a schema that matches a migrated SQLite file, table by table, for the copy (datacopy.py).
"""
import contextlib
import functools
import os
import re
import sqlite3
import threading

import psycopg
from psycopg import sql as pgsql
from psycopg.adapt import Loader
from psycopg_pool import ConnectionPool, PoolTimeout

POOL_SIZE = int(os.environ.get("REGULARS_PG_POOL", "16"))  # 8 request threads (a request and the platform) + jobs
_pool = None
_pool_lock = threading.Lock()


class _Number(Loader):
    """numeric -> int when whole, else float: what SQLite returns for SUM, AVG, ROUND and arithmetic."""

    def load(self, data):
        text = bytes(data).decode()
        if "." in text or "e" in text.lower() or text in ("NaN", "Infinity", "-Infinity"):
            return float(text)
        return int(text)


def _configure(conn):
    conn.adapters.register_loader("numeric", _Number)


def _reset(conn):
    """A connection back in the pool forgets its schema, read-only mode and timeout."""
    conn.execute("RESET ALL")


def pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            url = os.environ.get("DATABASE_URL")
            if not url:
                raise RuntimeError("REGULARS_DB=postgres needs DATABASE_URL")
            _pool = ConnectionPool(url, min_size=1, max_size=POOL_SIZE, kwargs={"autocommit": True},
                                   configure=_configure, reset=_reset, name="regulars", open=True)
    return _pool


def close_pool():
    """For tests and shutdown."""
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


# ---------- errors ----------

class OperationalError(sqlite3.OperationalError):
    """Bad SQL, a missing table or column, a lock timeout, a read-only refusal or a lost connection."""


class IntegrityError(sqlite3.IntegrityError):
    """A UNIQUE, NOT NULL, CHECK or primary key rule refused the row."""


class DataError(sqlite3.DataError):
    """A value Postgres can't store in the column."""


class ProgrammingError(sqlite3.ProgrammingError):
    """The call itself is wrong, such as the wrong number of parameters."""


class DatabaseError(sqlite3.DatabaseError):
    """Any other database error."""


def as_sqlite(e):
    state = getattr(e, "sqlstate", None) or ""
    if state.startswith("23"):
        kind = IntegrityError
    elif state.startswith("42") or state == "25006" or isinstance(e, (psycopg.OperationalError, PoolTimeout)):
        kind = OperationalError  # 42: syntax or access rule; 25006: a write on a read-only connection
    elif isinstance(e, psycopg.DataError):
        kind = DataError
    elif isinstance(e, (psycopg.ProgrammingError, psycopg.InterfaceError)):
        kind = ProgrammingError
    else:
        kind = DatabaseError
    err = kind(str(e).strip())
    err.sqlstate = state
    return err


@contextlib.contextmanager
def _sqlite_errors():
    try:
        yield
    except (psycopg.Error, PoolTimeout) as e:
        raise as_sqlite(e) from e


# ---------- `?` placeholders ----------

_TOKENS = re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|--[^\n]*|/\*.*?\*/|\?\d*|%", re.S)


@functools.lru_cache(maxsize=4096)
def translate(query):
    """SQLite's `?` -> psycopg's `%s`, and a literal % -> %% (psycopg reads % everywhere). A `?` inside a string,
    a quoted name or a comment is left alone. Numbered ?1 forms aren't used by the app and are refused."""
    def swap(m):
        t = m.group(0)
        if t == "%":
            return "%%"
        if t.startswith("?"):
            if t != "?":
                raise ValueError("numbered placeholder %s isn't supported" % t)
            return "%s"
        return t.replace("%", "%%")  # a string, a quoted name or a comment
    return _TOKENS.sub(swap, query)


_FIRST_WORD = re.compile(r"^\s*(?:--[^\n]*\n\s*|/\*.*?\*/\s*)*([A-Za-z]+)", re.S)
_STARTS_TRANSACTION = {"INSERT", "UPDATE", "DELETE", "REPLACE"}


def _first_word(query):
    m = _FIRST_WORD.match(query)
    return m.group(1).upper() if m else ""


# ---------- rows ----------

class Row(tuple):
    """A row read by position, or by column name in any case (as sqlite3.Row), with keys()."""

    def __new__(cls, values, keys, index):
        row = super().__new__(cls, values)
        row._keys, row._index = keys, index
        return row

    def keys(self):
        return list(self._keys)

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return tuple.__getitem__(self, self._index[key.lower()])
            except KeyError:
                raise IndexError("No item with that key") from None  # what sqlite3.Row raises
        return tuple.__getitem__(self, key)


def _row_factory(cursor):
    keys = [c.name for c in cursor.description or ()]
    index = {}
    for i, k in enumerate(keys):
        index.setdefault(k.lower(), i)  # the first column of a name wins, as in sqlite3.Row
    return lambda values: Row(values, keys, index)


# ---------- connections ----------

class Cursor:
    def __init__(self, conn):
        self._conn = conn
        self._cur = conn._raw.cursor(row_factory=_row_factory)

    def execute(self, query, params=()):
        self._conn._run(self._cur, query, params, many=False)
        return self

    def executemany(self, query, seq):
        self._conn._run(self._cur, query, seq, many=True)
        return self

    def fetchone(self):
        return self._cur.fetchone() if self._cur.description else None

    def fetchall(self):
        return self._cur.fetchall() if self._cur.description else []

    def fetchmany(self, size=1):
        return self._cur.fetchmany(size) if self._cur.description else []

    def __iter__(self):
        return iter(self.fetchall())

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def description(self):
        return self._cur.description

    @property
    def lastrowid(self):
        raise AttributeError("lastrowid isn't available on Postgres: add RETURNING id to the INSERT")

    def close(self):
        self._cur.close()


class Connection:
    def __init__(self, schema, timeout=5.0, readonly=False, hold=False):
        self.schema, self.readonly, self.hold = schema, readonly, hold
        self._pool = pool()
        self._in_transaction = False
        self._row_factory = None
        self._raw = None
        with _sqlite_errors():
            self._raw = self._pool.getconn(timeout=max(timeout, 5.0))
            self._setup(timeout)

    def _setup(self, timeout):
        schema, readonly = self.schema, self.readonly
        try:
            found = self._raw.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s", (schema,)).fetchone()
            if not found:
                if readonly or self.hold:
                    raise psycopg.OperationalError('no database "%s" (schema not found)' % schema)
                self._raw.execute(pgsql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(pgsql.Identifier(schema)))
            self._raw.execute("SELECT set_config('search_path', %s, false), set_config('lock_timeout', %s, false)",
                              (pgsql.Identifier(schema).as_string(self._raw), "%dms" % int(timeout * 1000)))
            if readonly:
                self._raw.execute("SET default_transaction_read_only = on")
            if self.hold:  # store.hold_writes: one transaction from the start, never committed
                self._begin()
        except BaseException:
            self._pool.putconn(self._raw)
            self._raw = None
            raise

    # sqlite3 compatibility: callers set conn.row_factory = store.Row; rows here are always Row.
    @property
    def row_factory(self):
        return self._row_factory

    @row_factory.setter
    def row_factory(self, value):
        self._row_factory = value

    @property
    def in_transaction(self):
        return self._in_transaction

    def cursor(self):
        return Cursor(self)

    def execute(self, query, params=()):
        return Cursor(self).execute(query, params)

    def executemany(self, query, seq):
        return Cursor(self).executemany(query, seq)

    def executescript(self, script):
        """Commits first, then runs the whole script, as sqlite3 does. No parameters."""
        self.commit()
        with _sqlite_errors():
            self._raw.execute(script)

    def _begin(self):
        if not self._in_transaction:  # callers translate errors
            self._raw.execute("BEGIN")
            self._in_transaction = True

    def _run(self, cur, query, params, many):
        with _sqlite_errors():
            self._run_pg(cur, query, params, many)

    def _run_pg(self, cur, query, params, many):
        word = _first_word(query)
        if word == "BEGIN":  # BEGIN IMMEDIATE and the like: a plain transaction (row locks come from the writes)
            self._begin()
            return
        if word in ("COMMIT", "END"):
            self.commit()
            return
        if word == "ROLLBACK" and not re.search(r"\bTO\b", query, re.I):
            self.rollback()
            return
        if word in _STARTS_TRANSACTION:
            self._begin()
        q = translate(query)
        if not self._in_transaction:
            (cur.executemany if many else cur.execute)(q, params if many else (params or ()))
            return
        self._raw.execute("SAVEPOINT store_statement")
        try:
            (cur.executemany if many else cur.execute)(q, params if many else (params or ()))
        except psycopg.Error:
            self._raw.execute("ROLLBACK TO SAVEPOINT store_statement")
            raise
        self._raw.execute("RELEASE SAVEPOINT store_statement")

    def _end(self, word):
        if self._in_transaction:
            self._in_transaction = False
            with _sqlite_errors():
                self._raw.execute(word)

    def commit(self):
        """Held (store.hold_writes): rolls back and starts over, so nothing is ever kept."""
        self._end("ROLLBACK" if self.hold else "COMMIT")
        if self.hold:
            with _sqlite_errors():
                self._begin()

    def rollback(self):
        self._end("ROLLBACK")
        if self.hold:
            with _sqlite_errors():
                self._begin()

    def close(self):
        if self._raw is None:
            return
        try:
            self._end("ROLLBACK")
        finally:
            self._pool.putconn(self._raw)
            self._raw = None

    def __enter__(self):
        return self

    def __exit__(self, kind, value, tb):
        """As sqlite3: commit on success, roll back on an error. Doesn't close."""
        self.commit() if kind is None else self.rollback()
        return False

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def connect(schema, timeout=5.0, readonly=False, hold=False):
    return Connection(schema, timeout=timeout, readonly=readonly, hold=hold)


# ---------- a schema that matches a SQLite file ----------

_TYPES = (("INT", "bigint"), ("CHAR", 'text COLLATE "C"'), ("CLOB", 'text COLLATE "C"'), ("TEXT", 'text COLLATE "C"'),
          ("REAL", "double precision"), ("FLOA", "double precision"), ("DOUB", "double precision"), ("BLOB", "bytea"))
# SQLite's "now" defaults, as the same UTC text SQLite writes.
_NOW = {"current_timestamp": "YYYY-MM-DD HH24:MI:SS", "datetime('now')": "YYYY-MM-DD HH24:MI:SS",
        "current_date": "YYYY-MM-DD", "date('now')": "YYYY-MM-DD",
        "current_time": "HH24:MI:SS", "time('now')": "HH24:MI:SS"}
_LITERAL = re.compile(r"^(?:-?\d+(?:\.\d+)?|'(?:[^']|'')*'|NULL)$", re.I)


def _pg_type(sqlite_type, table, column):
    t = (sqlite_type or "").upper()
    for key, pg in _TYPES:
        if key in t:
            return pg
    if t == "":
        return 'text COLLATE "C"'
    raise ValueError("%s.%s: no Postgres type for %r" % (table, column, sqlite_type))


def _default(value, table, column):
    v = value.strip()
    while v.startswith("(") and v.endswith(")"):
        v = v[1:-1].strip()
    now = _NOW.get(re.sub(r"\s+", "", v).lower())
    if now:
        return "(to_char(now() AT TIME ZONE 'UTC', '%s'))" % now
    if _LITERAL.match(v):
        return v
    raise ValueError("%s.%s: default %r isn't copied automatically" % (table, column, value))


def _checks(create_sql):
    """The CHECK (...) expressions in a CREATE TABLE, with balanced parentheses."""
    out, i, text = [], 0, create_sql
    for m in re.finditer(r"\bCHECK\s*\(", text, re.I):
        depth, j = 1, m.end()
        while j < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            j += 1
        out.append(text[m.end():j - 1].strip())
    return out


def _quote(name):
    return '"%s"' % name.replace('"', '""')


def table_ddl(src, table):
    """CREATE TABLE and CREATE INDEX statements for one SQLite table (src: a sqlite3 connection), in the same column
    order. INTEGER PRIMARY KEY becomes an identity column (the copy sets it past the highest id). Foreign keys are not
    created: SQLite doesn't enforce them here (PRAGMA foreign_keys is off), so live rows may not satisfy them."""
    cols = src.execute("PRAGMA table_info(%s)" % _quote(table)).fetchall()
    create = src.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
    pk = [c[1] for c in sorted((c for c in cols if c[5]), key=lambda c: c[5])]
    identity = len(pk) == 1 and next(c for c in cols if c[1] == pk[0])[2].upper() == "INTEGER"
    lines = []
    for _, name, ctype, notnull, default, is_pk in cols:
        if identity and name == pk[0]:
            lines.append("%s bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY" % _quote(name))
            continue
        line = "%s %s" % (_quote(name), _pg_type(ctype, table, name))
        if notnull:
            line += " NOT NULL"
        if default is not None:
            line += " DEFAULT " + _default(default, table, name)
        lines.append(line)
    if pk and not identity:
        lines.append("PRIMARY KEY (%s)" % ", ".join(_quote(c) for c in pk))
    indexes = []
    for _, iname, unique, origin, partial in src.execute("PRAGMA index_list(%s)" % _quote(table)).fetchall():
        if origin == "pk":
            continue
        if partial:
            raise ValueError("%s: partial index %s isn't copied automatically" % (table, iname))
        info = src.execute("PRAGMA index_xinfo(%s)" % _quote(iname)).fetchall()
        keycols = [r for r in info if r[5]]  # key columns, in order
        if any(r[1] < 0 for r in keycols):
            raise ValueError("%s: expression index %s isn't copied automatically" % (table, iname))
        spec = ", ".join(_quote(r[2]) + (" DESC" if r[3] else "") for r in keycols)
        if origin == "u":
            lines.append("UNIQUE (%s)" % spec)
        else:
            indexes.append("CREATE %sINDEX %s ON %s (%s)" % ("UNIQUE " if unique else "", _quote(iname), _quote(table), spec))
    for expr in _checks(create):
        lines.append("CHECK (%s)" % expr)
    return ["CREATE TABLE %s (\n  %s\n)" % (_quote(table), ",\n  ".join(lines))] + indexes


def reserved_words(conn):
    return {r[0] for r in conn._raw.execute("SELECT word FROM pg_get_keywords() WHERE catcode IN ('R', 'T')")}


def build_schema(src, conn):
    """Make conn's schema match the SQLite file src (a sqlite3 connection to a fully migrated file): every table,
    column, type, default, NOT NULL, primary key, UNIQUE, CHECK and index. Refuses a schema that already has tables,
    so it can never change data that is there. One transaction: all or nothing.

    Returns {"tables": n, "indexes": n, "reserved": [...]}: reserved lists table.column names that Postgres reserves
    (end, window); the app's SQL must quote them before it can run on Postgres."""
    have = conn._raw.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema=%s",
                             (conn.schema,)).fetchone()[0]
    if have:
        raise RuntimeError("schema %s already has %d tables; build_schema only fills an empty one" % (conn.schema, have))
    tables = [r[0] for r in src.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    statements = [s for t in tables for s in table_ddl(src, t)]
    words = reserved_words(conn)
    reserved = sorted("%s.%s" % (t, c[1]) for t in tables for c in src.execute("PRAGMA table_info(%s)" % _quote(t))
                      if c[1].lower() in words or t.lower() in words)
    conn.commit()
    with _sqlite_errors():
        conn._begin()
        try:
            for s in statements:
                conn._raw.execute(s)
        except BaseException:
            conn.rollback()
            raise
    conn.commit()
    return {"tables": len(tables), "indexes": sum(s.startswith("CREATE ") and " INDEX " in s for s in statements),
            "reserved": reserved}
