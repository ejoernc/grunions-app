"""Who can do what in a group: the access levels and their areas (Slice 3, Read me pick 1, Dec 14, 2026).

Levels, highest first: Owner · Admin · Board · Admin lite · Coach · Member. Each group stores its own (D-001).

- Owner: one per group. Everything an Admin has, and alone can delete the group or hand ownership on. Stored in
  group_owner (migration 0003_group_owner); the owner is also an Admin, so every existing admin check keeps working.
- Admin and Board: everything in Manage, as today (is_admin or board_member).
- Admin lite: activities, group settings and tools. Never People, pricing and charges, or the staff chats. An admin
  can switch any of the three areas off for one person (Permissions · Admin lite, Figma 310:85).
- Sport admin is a title for one sport and adds no access.

Pure SQLite, so it runs without the app.
"""
import sqlite3

# Areas of Manage, in the order the Permissions pages list them (Figma 310:85 / 310:180).
AREAS = (
    ("activities", "Activities", "Schedule, Lineup, requests, email"),
    ("people", "People", "Roster, roles, compliance"),
    ("club", "Group settings", "Sports, venues, documents, sharing"),
    ("pricing", "Pricing & charges", "Plans, group fees, Mark paid"),
    ("staff_chats", "Staff chats", "Coaches and board chats"),
    ("tools", "Tools", "QR, data, usage, weather"),
)
LITE_AREAS = ("activities", "club", "tools")      # what Admin lite can be given
ADMIN_ONLY = ("people", "pricing", "staff_chats")  # Admin and Owner (Board keeps today's Manage)
LEVEL_WORDS = {
    "owner": ("Owner", "everything, one per group"),
    "admin": ("Admin", "everything in Manage"),
    "admin_lite": ("Admin lite", "settings and tools, no money or staff chats"),
    "coach": ("Coach", "schedule and check-in"),
}
_OFF_KEY = "admin_lite_off:%d"  # club_flags: areas an admin switched off for one Admin lite person, comma separated


def owner_id(d):
    """The owner's member id, or None while the group has none recorded."""
    try:
        row = d.execute("SELECT member_id FROM group_owner WHERE id=1").fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] if row else None


def is_owner(d, m):
    return bool(m) and owner_id(d) == _id(m)


def set_owner(d, member_id):
    """Record the owner (the group's creator). The owner is always an Admin."""
    d.execute("INSERT INTO group_owner(id, member_id, since) VALUES(1,?,datetime('now')) "
              "ON CONFLICT(id) DO UPDATE SET member_id=excluded.member_id, since=excluded.since", (member_id,))
    d.execute("UPDATE members SET is_admin=1 WHERE id=?", (member_id,))


def transfer_choices(d):
    """Who the owner can hand the group to: everyone else on the roster who is an Admin."""
    return d.execute("""SELECT * FROM members WHERE is_admin=1 AND removed_at IS NULL AND COALESCE(role,'')!='system'
        AND id<>COALESCE((SELECT member_id FROM group_owner WHERE id=1),0) ORDER BY last, first, id""").fetchall()


def transfer(d, by, to_id):
    """Only the owner hands ownership on, and only to another Admin. The old owner stays on as an Admin."""
    if not is_owner(d, by):
        raise PermissionError("Only the owner can transfer ownership.")
    if not any(r["id"] == to_id for r in transfer_choices(d)):
        raise ValueError("Choose an admin.")
    set_owner(d, to_id)


def guard_owner(d, member_id, losing_admin=False, removing=False):
    """The owner can't be removed from the group or lose Admin. Raises ValueError with the words to show."""
    if member_id is None or owner_id(d) != member_id:
        return
    if removing:
        raise ValueError("The owner can’t be removed. Transfer ownership first.")
    if losing_admin:
        raise ValueError("The owner stays an Admin. Transfer ownership first.")


def _id(m):
    if m is None:
        return None
    return m if isinstance(m, int) else m["id"]


def _get(m, key, default=0):
    try:
        return m[key]
    except (KeyError, IndexError, TypeError):
        return default


def has_admin_lite(d, m):
    try:
        return d.execute("""SELECT 1 FROM leadership_members lm JOIN leadership_roles r ON r.id=lm.role_id
            WHERE lm.member_id=? AND r.permission='admin_lite' LIMIT 1""", (_id(m),)).fetchone() is not None
    except sqlite3.OperationalError:
        return False


def level(d, m):
    """owner · admin · board · admin_lite · coach · member. Board is admin-level in Manage today (is_club_admin)."""
    if not m:
        return "member"
    if is_owner(d, m):
        return "owner"
    if _get(m, "is_admin"):
        return "admin"
    if _get(m, "board_member"):
        return "board"
    if has_admin_lite(d, m):
        return "admin_lite"
    if (_get(m, "role", "") or "") == "coach":
        return "coach"
    return "member"


def lite_off(d, member_id):
    """Areas an admin switched off for this Admin lite person."""
    try:
        row = d.execute("SELECT value FROM club_flags WHERE key=?", (_OFF_KEY % member_id,)).fetchone()
    except sqlite3.OperationalError:
        return set()
    return {a for a in (row[0] if row else "").split(",") if a in LITE_AREAS}


def set_lite_areas(d, member_id, areas):
    """Save which of Activities, Group settings and Tools one Admin lite person has."""
    off = [a for a in LITE_AREAS if a not in set(areas)]
    d.execute("CREATE TABLE IF NOT EXISTS club_flags(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')")
    d.execute("INSERT INTO club_flags(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
              (_OFF_KEY % member_id, ",".join(off)))


def areas(d, m):
    """The Manage areas this person can open."""
    lv = level(d, m)
    if lv in ("owner", "admin", "board"):
        return {a for a, _, _ in AREAS}
    if lv == "admin_lite":
        return set(LITE_AREAS) - lite_off(d, _id(m))
    return set()


def can(d, m, action):
    """One check for the areas of Manage and the owner's two actions. action is an area key (see AREAS),
    'delete_group' or 'transfer_ownership'."""
    if action in ("delete_group", "transfer_ownership"):
        return is_owner(d, m)
    return action in areas(d, m)
