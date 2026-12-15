"""Regulars hosts many groups (D-068). Each group keeps its own database file, exactly as Grunions does today;
this small platform database lists the groups and which emails belong to which group, so Join can search groups,
a private group's 6-digit code can be checked (D-069, D-076), and sign-in finds a person's groups.

Additive only: nothing here rewrites or deletes a group's rows. Grunions is registered on first use, pointing at its
existing database file.
"""
import os
import re
import secrets
import sqlite3  # only for error names in open PRs written before store.py; use store.* (PR D removes it)

import migrations
import store
import records  # noqa: F401  registers the Slice 1 migrations (associations, typed records)

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups(
  slug TEXT PRIMARY KEY, name TEXT NOT NULL, sport_line TEXT, city TEXT, tone TEXT DEFAULT 'sun',
  description TEXT, listed INTEGER NOT NULL DEFAULT 1, join_code TEXT UNIQUE, db_file TEXT NOT NULL,
  position INTEGER NOT NULL DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS group_people(
  email TEXT NOT NULL, slug TEXT NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(email, slug));
"""

TONES = ("sun", "sky", "tangerine", "lime", "aqua", "cobalt", "bubblegum", "grape", "cherry", "mango", "lavender", "sage", "stone", "blush")


def connect(path):
    d = store.connect(path, timeout=10)
    d.executescript(SCHEMA)
    if "public_page" not in [r[1] for r in d.execute("PRAGMA table_info(groups)")]:
        d.execute("ALTER TABLE groups ADD COLUMN public_page INTEGER NOT NULL DEFAULT 0")  # D-091: off until the group turns it on
        d.commit()
    if "banner" not in [r[1] for r in d.execute("PRAGMA table_info(groups)")]:
        d.execute("ALTER TABLE groups ADD COLUMN banner TEXT")  # D-117: the Group profile banner (a file on the uploads disk)
        d.commit()
    cols = [r[1] for r in d.execute("PRAGMA table_info(groups)")]
    for col in ("logo", "region", "country"):  # D-128: the group's logo (uploads disk) and where its city is
        if col not in cols:
            try:
                d.execute("ALTER TABLE groups ADD COLUMN %s TEXT" % col)
                d.commit()
            except Exception as exc:  # another worker added it first (seen on the Dec 13 deploy); SQLite or Postgres wording
                if "duplicate column" not in str(exc) and "already exists" not in str(exc): raise
                d.rollback()
    migrations.run(d, migrations.PLATFORM)  # Slice 0: new schema changes run once per file, after a backup
    return d


def ensure_default(d, slug, name, db_file, sport_line="", city=""):
    """Register the original club (Grunions) on its existing file. Never changes a row that is already there."""
    d.execute("INSERT OR IGNORE INTO groups(slug, name, sport_line, city, db_file, position) VALUES(?,?,?,?,?,0)",
              (slug, name, sport_line, city, db_file))
    d.commit()


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:40] or "group"


def initials(name):
    words = [w for w in re.split(r"[\s\-]+", name or "") if w]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[1][0]).upper()


def all_groups(d):
    return d.execute("SELECT * FROM groups ORDER BY position, name").fetchall()


def listed(d, q=""):
    """Groups that chose to be found in search (D-069). Matches name, sport or city."""
    rows = d.execute("SELECT * FROM groups WHERE listed=1 ORDER BY position, name").fetchall()
    q = (q or "").strip().lower()
    if not q:
        return rows
    return [r for r in rows if q in " ".join(str(r[k] or "") for k in ("name", "sport_line", "city")).lower()]


def get(d, slug):
    return d.execute("SELECT * FROM groups WHERE slug=?", (slug or "",)).fetchone()


def clean_code(raw):
    digits = re.sub(r"\D", "", raw or "")
    return digits if len(digits) == 6 else ""


def by_code(d, raw):
    """A private group by its 6-digit code; spaces and dashes are ignored (D-076)."""
    code = clean_code(raw)
    return d.execute("SELECT * FROM groups WHERE join_code=?", (code,)).fetchone() if code else None


def format_code(code):
    return "%s %s" % (code[:3], code[3:]) if code and len(code) == 6 else (code or "")


def _fresh_code(d):
    while True:
        code = "%06d" % secrets.randbelow(1000000)
        if code[0] != "0" and not d.execute("SELECT 1 FROM groups WHERE join_code=?", (code,)).fetchone():
            return code


def set_listed(d, slug, on):
    """Turning listing off makes the group private and gives it a code if it has none (D-069)."""
    g = get(d, slug)
    if not g:
        return None
    code = g["join_code"] or (None if on else _fresh_code(d))
    d.execute("UPDATE groups SET listed=?, join_code=? WHERE slug=?", (1 if on else 0, code, slug))
    d.commit()
    return get(d, slug)


def new_code(d, slug):
    """New code: the old one stops working."""
    code = _fresh_code(d)
    d.execute("UPDATE groups SET join_code=? WHERE slug=?", (code, slug))
    d.commit()
    return code


def link_person(d, email, slug, member_id):
    d.execute("INSERT OR REPLACE INTO group_people(email, slug, member_id) VALUES(?,?,?)",
              ((email or "").strip().lower(), slug, int(member_id)))
    d.commit()


def groups_for(d, email):
    """The groups an email belongs to, in the platform's order."""
    return d.execute("""SELECT g.*, gp.member_id FROM group_people gp JOIN groups g ON g.slug=gp.slug
                        WHERE gp.email=? ORDER BY g.position, g.name""", ((email or "").strip().lower(),)).fetchall()


def add_group(d, name, db_file, sport_line="", city="", description="", listed_on=True, tone="sun", slug=None, code=None):
    slug = slug or slugify(name)
    n = d.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM groups").fetchone()[0]
    d.execute("""INSERT OR IGNORE INTO groups(slug, name, sport_line, city, tone, description, listed, join_code, db_file, position)
                 VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (slug, name, sport_line, city, tone if tone in TONES else "sun", description, 1 if listed_on else 0,
               code or (None if listed_on else _fresh_code(d)), db_file, n))
    d.commit()
    return get(d, slug)
