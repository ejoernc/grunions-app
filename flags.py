"""Per-group feature switches (Slice 0). A switch reads the group's own setting (group_flags in its file), then the
platform default (platform_flags in regulars.db), then the value in code. So a slice ships off, turns on for one group
first, and turns off again without a deploy. The tables come from migrations.py.

Until the Platform area has a screen for this, switches are set from a shell next to the data (Render shell, or a
local copy made with datacopy.py):

    python flags.py --data-dir /data list
    python flags.py --data-dir /data set grunions show_discover on
    python flags.py --data-dir /data set platform show_discover off
    python flags.py --data-dir /data clear grunions show_discover

saving_paused is the one platform-only switch: on, no request, job or background thread changes any database (see
app.saving_paused). It's for the move to Postgres (D-156): turn it on, wait a minute, take the snapshot.
"""
import argparse
import datetime
import os
import sqlite3
import sys

import store

# key: (constant in app.py that holds the value in code, what it shows). Every switch the app reads is here.
SWITCHES = {
    "show_discover": ("SHOW_DISCOVER", "Discover in Everything, and the /discover page"),
    "show_find_team": ("SHOW_FIND_TEAM", "Find or join a team"),
    "show_everything": ("SHOW_EVERYTHING", "The Everything place in the nav"),
    "show_home_sport_chips": ("SHOW_HOME_SPORT_CHIPS", "All and sport chips on Home and Schedule"),
    "show_interest_check": ("SHOW_INTEREST_CHECK", "Check interest first on Lineup events"),
    "hand_check_records": ("HAND_CHECK_RECORDS", "Insurance in typed fields: Check <association> on a person, Add your number on Profile"),
    "sport_requirements": ("SPORT_REQUIREMENTS", "Sport insurance from the association list, typed requirements, the First Going insurance step for every sport"),
    "saving_paused": ("SAVING_PAUSED", "Pause saving everywhere for the move to Postgres (D-156); platform only"),
}
PLATFORM_ONLY = {"saving_paused"}  # set for the whole platform, never for one group
GROUP_TABLE, PLATFORM_TABLE = "group_flags", "platform_flags"


def stored(conn, table, key):
    """True or False when a row is set, None when it isn't (or the table isn't there yet)."""
    if conn is None:
        return None
    try:
        row = conn.execute("SELECT value FROM %s WHERE key=?" % table, (key,)).fetchone()
    except store.OperationalError:
        return None
    return None if row is None else bool(row[0])


def value(key, group_conn, platform_conn, default):
    if key not in SWITCHES:
        raise KeyError("unknown switch " + key)
    if key in PLATFORM_ONLY:
        group_conn = None
    for conn, table in ((group_conn, GROUP_TABLE), (platform_conn, PLATFORM_TABLE)):
        v = stored(conn, table, key)
        if v is not None:
            return v
    return bool(default)


def put(conn, table, key, on, by=""):
    if key not in SWITCHES:
        raise KeyError("unknown switch " + key)
    conn.execute("INSERT INTO %s(key, value, set_at, set_by) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, set_at=excluded.set_at, set_by=excluded.set_by" % table,
                 (key, 1 if on else 0, datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), by))
    conn.commit()


def clear(conn, table, key):
    conn.execute("DELETE FROM %s WHERE key=?" % table, (key,))
    conn.commit()


# ---------- command line ----------

def _open(path, table):
    if not os.path.exists(path):
        sys.exit("No database at %s" % path)
    conn = sqlite3.connect(path, timeout=10)
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
        sys.exit("%s has no %s table yet. Open the app once after this change ships, so its migration runs." % (path, table))
    return conn


def _target(data_dir, name):
    """('platform_flags', regulars.db) or ('group_flags', that group's file, as regulars.db lists it)."""
    platform = os.path.join(data_dir, "regulars.db")
    if name == "platform":
        return PLATFORM_TABLE, platform
    p = sqlite3.connect("file:%s?mode=ro" % platform, uri=True)
    row = p.execute("SELECT db_file FROM groups WHERE slug=?", (name,)).fetchone()
    p.close()
    if not row:
        sys.exit("No group %r in %s" % (name, platform))
    return GROUP_TABLE, row[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read and set feature switches.")
    ap.add_argument("--data-dir", required=True, help="the folder holding regulars.db (on Render: /data)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    s = sub.add_parser("set"); s.add_argument("group"); s.add_argument("key", choices=sorted(SWITCHES)); s.add_argument("state", choices=("on", "off"))
    c = sub.add_parser("clear"); c.add_argument("group"); c.add_argument("key", choices=sorted(SWITCHES))
    a = ap.parse_args(argv)
    if a.cmd == "list":
        platform = os.path.join(a.data_dir, "regulars.db")
        p = sqlite3.connect("file:%s?mode=ro" % platform, uri=True)
        groups = p.execute("SELECT slug, db_file FROM groups ORDER BY position, name").fetchall()
        widths = [max(len(g[0]), 3) for g in groups]
        print("%-24s %-10s %s" % ("switch", "platform", "  ".join(g[0].ljust(w) for g, w in zip(groups, widths))))
        for key in sorted(SWITCHES):
            cells = []
            for _, path in groups:
                g = sqlite3.connect("file:%s?mode=ro" % path, uri=True) if os.path.exists(path) else None
                v = stored(g, GROUP_TABLE, key)
                cells.append("-" if v is None else ("on" if v else "off"))
                if g: g.close()
            v = stored(p, PLATFORM_TABLE, key)
            print("%-24s %-10s %s" % (key, "-" if v is None else ("on" if v else "off"), "  ".join(c.ljust(w) for c, w in zip(cells, widths))))
        print("- = not set here (falls back to the platform default, then the value in app.py)")
        return
    if a.key in PLATFORM_ONLY and a.group != "platform":
        sys.exit("%s is set for the whole platform only: flags.py --data-dir %s %s platform %s%s"
                 % (a.key, a.data_dir, a.cmd, a.key, " " + a.state if a.cmd == "set" else ""))
    table, path = _target(a.data_dir, a.group)
    conn = _open(path, table)
    if a.cmd == "set":
        put(conn, table, a.key, a.state == "on", "flags.py")
        print("%s %s for %s" % (a.key, a.state, a.group))
    else:
        clear(conn, table, a.key)
        print("%s cleared for %s" % (a.key, a.group))


if __name__ == "__main__":
    main()
