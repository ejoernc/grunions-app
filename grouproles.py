"""A group's own roles (D-078): Manage › Club › Roles. Each role has a name, an access level (member · coach · admin)
and, for coach access, whether the coaches' pass applies. The defaults are Member, Coach, Part-time coach and Admin.

Access is still stored where every check already reads it (members.role, members.is_admin, members.coach_lite), so
nothing else changes: assigning a role writes those columns, and members.role_id remembers which role it was.
Outside Manage, people show by access (a Part-time coach is a Coach); only Manage shows the role's own name."""

ACCESS = ("member", "coach", "admin")
ACCESS_WORDS = {"member": "Member", "coach": "Coach", "admin": "Admin"}
ACCESS_LINES = {"member": "RSVP, chat, Lineup", "coach": "Schedule, check-in, coaches chat, coach requirements",
                "admin": "Everything in Manage"}
DEFAULTS = (("member", "Member", "member", 0), ("coach", "Coach", "coach", 1),
            ("", "Part-time coach", "coach", 0), ("admin", "Admin", "admin", 0), ("board", "Board", "admin", 0))
# Thread (D-079): a role's chat and whether members can ask it from Ask the group. Board → board chat and Ask the board;
# coach access → the coaches chats and Ask the coaches. Other roles have no thread yet.


def ensure(d):
    _ensure_roles(d)
    ensure_threads(d)


def _ensure_roles(d):
    """Additive: the roles table, seeded once with the defaults, and part-time coaches (coach_lite) moved onto it."""
    d.execute("""CREATE TABLE IF NOT EXISTS club_roles(id INTEGER PRIMARY KEY, name TEXT NOT NULL, access TEXT NOT NULL DEFAULT 'member',
        coach_pass INTEGER NOT NULL DEFAULT 0, builtin TEXT NOT NULL DEFAULT '', sort INTEGER NOT NULL DEFAULT 0)""")
    cols = [r[1] for r in d.execute("PRAGMA table_info(club_roles)")]
    for c in ("chat", "asked"):
        if c not in cols:
            d.execute("ALTER TABLE club_roles ADD COLUMN %s INTEGER NOT NULL DEFAULT 0" % c)
            d.execute("UPDATE club_roles SET %s=1 WHERE builtin='coach'" % c)
            if c == "chat": d.execute("UPDATE club_roles SET chat=1 WHERE builtin='' AND access='coach'")
    if d.execute("SELECT COUNT(*) FROM club_roles").fetchone()[0]:
        if not d.execute("SELECT 1 FROM club_roles WHERE builtin='board'").fetchone():
            sort = d.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM club_roles").fetchone()[0]
            d.execute("INSERT INTO club_roles(name, access, coach_pass, builtin, sort, chat, asked) VALUES('Board','admin',0,'board',?,1,1)", (sort,))
        return
    for i, (key, name, access, coach_pass) in enumerate(DEFAULTS):
        thread = 1 if key in ("coach", "board") else 0
        d.execute("INSERT INTO club_roles(name, access, coach_pass, builtin, sort, chat, asked) VALUES(?,?,?,?,?,?,?)",
                  (name, access, coach_pass, key, i, 1 if (thread or access == "coach") else 0, thread))
    part = d.execute("SELECT id FROM club_roles WHERE builtin='' AND access='coach' AND coach_pass=0").fetchone()
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    if part and "coach_lite" in cols and "role_id" in cols:
        d.execute("UPDATE members SET role_id=? WHERE role='coach' AND COALESCE(coach_lite,0)=1 AND COALESCE(is_admin,0)=0", (part[0],))


def all_roles(d):
    return d.execute("SELECT * FROM club_roles ORDER BY sort, id").fetchall()


def get(d, role_id):
    return d.execute("SELECT * FROM club_roles WHERE id=?", (role_id,)).fetchone()


def on_board(m):
    return bool("board_member" in m.keys() and m["board_member"])


def access_of(m):
    """What a member can do, from the columns every check reads. Board members are admins (is_club_admin)."""
    if m["is_admin"] or on_board(m):
        return "admin"
    return "coach" if (m["role"] or "") == "coach" else "member"


def _lite(m):
    return bool("coach_lite" in m.keys() and m["coach_lite"])


def _fits(r, m, access):
    if r["access"] != access:
        return False
    if access == "coach":
        return bool(r["coach_pass"]) != _lite(m)
    if access == "admin":
        return (r["builtin"] == "board") == on_board(m)
    return True


def effective(d, m, roles=None):
    """The role a member holds. members.role_id when it still matches their access; otherwise the default role for
    that access (a coach without the pass falls to the first coach role without it)."""
    roles = roles if roles is not None else all_roles(d)
    access = access_of(m)
    rid = m["role_id"] if "role_id" in m.keys() else None
    for r in roles:
        if r["id"] == rid and _fits(r, m, access):
            return r
    same = [r for r in roles if _fits(r, m, access)]
    same.sort(key=lambda r: (r["builtin"] == "", r["sort"]))
    return same[0] if same else None


def name_of(d, m, roles=None):
    r = effective(d, m, roles)
    return r["name"] if r else ACCESS_WORDS[access_of(m)]


def counts(d):
    roles = all_roles(d)
    out = {r["id"]: 0 for r in roles}
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,1)=1"):
        r = effective(d, m, roles)
        if r: out[r["id"]] += 1
    return out


def assign(d, member_id, role_id):
    """Give someone a role: writes access to the columns every check reads, and remembers the role."""
    r = get(d, role_id)
    if not r:
        raise ValueError("That role doesn't exist.")
    board = r["builtin"] == "board"
    if not board:
        title = d.execute("""SELECT r.name FROM leadership_members lm JOIN leadership_roles r ON r.id=lm.role_id
            WHERE lm.member_id=? AND r.board=1 LIMIT 1""", (member_id,)).fetchone() if _has(d, "leadership_roles") else None
        if title:
            raise ValueError("They hold %s, a board title. Change that in Staff first." % title[0])
    if r["access"] != "admin" and not board:
        import access
        access.guard_owner(d, member_id, losing_admin=True)  # Slice 3: the owner stays an Admin
    if r["access"] != "admin":
        m = d.execute("SELECT is_admin, COALESCE(board_member,0) AS b FROM members WHERE id=?", (member_id,)).fetchone()
        if m and (m["is_admin"] or m["b"]) and d.execute("""SELECT COUNT(*) FROM members WHERE (is_admin=1 OR COALESCE(board_member,0)=1)
                AND COALESCE(role,'')!='system'""").fetchone()[0] <= 1:
            raise ValueError("The club needs an admin. Give someone else Admin first.")
    d.execute("UPDATE members SET board_member=? WHERE id=?", (1 if board else 0, member_id))
    if board:
        d.execute("UPDATE members SET role_id=? WHERE id=?", (r["id"], member_id))
    elif r["access"] == "admin":
        d.execute("UPDATE members SET is_admin=1, role_id=? WHERE id=?", (r["id"], member_id))
    elif r["access"] == "coach":
        d.execute("UPDATE members SET role='coach', is_admin=0, coach_lite=?, role_id=? WHERE id=?", (0 if r["coach_pass"] else 1, r["id"], member_id))
    else:
        d.execute("UPDATE members SET role='athlete', is_admin=0, coach_lite=0, role_id=? WHERE id=?", (r["id"], member_id))
    return r


def _has(d, table):
    return bool(d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())


THREADS = (("coaches", "Coaches chat", "Ask the coaches"), ("board", "Board chat", "Ask the board"))


def ensure_threads(d):
    """D-080: which roles are in each thread, and which of them members can ask. Many roles per thread (Coach and
    Part-time coach in the coaches chat). Seeded once: Coach in + asked, other coach roles in, Board in + asked;
    Admin and Member in none."""
    d.execute("""CREATE TABLE IF NOT EXISTS role_threads(role_id INTEGER NOT NULL, thread TEXT NOT NULL,
        chat INTEGER NOT NULL DEFAULT 0, asked INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(role_id, thread))""")
    if d.execute("SELECT COUNT(*) FROM role_threads").fetchone()[0]:
        return
    for r in all_roles(d):
        if r["builtin"] == "board":
            d.execute("INSERT INTO role_threads VALUES(?, 'board', 1, 1)", (r["id"],))
        elif r["access"] == "coach":
            d.execute("INSERT INTO role_threads VALUES(?, 'coaches', 1, ?)", (r["id"], 1 if r["builtin"] == "coach" else int(bool(r["asked"]))))


def threads_of(d, role_id):
    """{thread: (in the chat, can be asked)} for one role."""
    out = {key: (False, False) for key, _c, _a in THREADS}
    for row in d.execute("SELECT thread, chat, asked FROM role_threads WHERE role_id=?", (role_id,)):
        out[row["thread"]] = (bool(row["chat"]), bool(row["asked"]))
    return out


def set_threads(d, role_id, picks):
    """picks: {thread: (chat, asked)}. Asked needs the chat: you answer where you talk."""
    for key, (chat, asked) in picks.items():
        d.execute("""INSERT INTO role_threads(role_id, thread, chat, asked) VALUES(?,?,?,?)
            ON CONFLICT(role_id, thread) DO UPDATE SET chat=excluded.chat, asked=excluded.asked""",
                  (role_id, key, int(bool(chat)), int(bool(chat and asked))))


def in_thread(d, m, thread, kind="chat"):
    """Whether a member's role is in a thread (kind='chat') or is asked there (kind='asked')."""
    if not m:
        return False
    if kind == "chat" and key_is_open(d, thread):
        return True  # D-082: Everyone in the club
    try:
        r = effective(d, m)
    except Exception:
        r = None
    ids = [r["id"]] if r else []
    if (m["role"] or "") == "coach" and (not r or r["access"] != "coach"):
        # On the board (or an admin) and still coaching: the coach role they'd have counts for threads too.
        coach = next((x for x in all_roles(d) if _fits(x, m, "coach")), None)
        if coach: ids.append(coach["id"])
    for rid in ids:
        row = d.execute("SELECT chat, asked FROM role_threads WHERE role_id=? AND thread=?", (rid, thread)).fetchone()
        if row and row[kind]:
            return True
    return False


def key_is_open(d, key):
    return key.startswith("th:") and bool(thread_rules(d, key).get("open"))


def in_coach_thread(d, m, kind="chat"):
    return in_thread(d, m, "coaches", kind)


def save(d, role_id, name, access, coach_pass):
    """New or edited role. A default role keeps its access. Changing a role's access or pass updates its people."""
    name = " ".join((name or "").split())[:60]
    if len(name) < 2:
        raise ValueError("Add a name.")
    if access not in ACCESS:
        raise ValueError("Pick what this role can do.")
    clash = d.execute("SELECT id FROM club_roles WHERE lower(name)=lower(?) AND id!=?", (name, role_id or 0)).fetchone()
    if clash:
        raise ValueError("There's already a role called %s." % name)
    coach_pass = 1 if (access == "coach" and coach_pass) else 0
    if role_id is None:
        sort = d.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM club_roles WHERE access!='admin'").fetchone()[0]
        d.execute("UPDATE club_roles SET sort=sort+1 WHERE access='admin' AND sort>=?", (sort,))
        return d.execute("INSERT INTO club_roles(name, access, coach_pass, sort) VALUES(?,?,?,?)", (name, access, coach_pass, sort)).lastrowid
    r = get(d, role_id)
    if not r:
        raise ValueError("That role doesn't exist.")
    if r["builtin"]:
        access = r["access"]
        coach_pass = 1 if (access == "coach" and coach_pass) else 0
    held = [m["id"] for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system'") if (effective(d, m) or {"id": 0})["id"] == role_id]
    if access != r["access"] and r["access"] == "admin" and held:
        admins = d.execute("SELECT COUNT(*) FROM members WHERE is_admin=1").fetchone()[0]
        if admins <= len(held):
            raise ValueError("The club needs an admin. Give someone else Admin first.")
    d.execute("UPDATE club_roles SET name=?, access=?, coach_pass=? WHERE id=?", (name, access, coach_pass, role_id))
    for mid in held:
        if access != "admin":
            d.execute("UPDATE members SET is_admin=0 WHERE id=?", (mid,))
        assign(d, mid, role_id)
    return role_id


def delete(d, role_id):
    r = get(d, role_id)
    if not r:
        raise ValueError("That role doesn't exist.")
    if r["builtin"]:
        raise ValueError("%s is a default role. Rename it instead." % r["name"])
    n = counts(d).get(role_id, 0)
    if n:
        raise ValueError("Give %s another role first." % ("the 1 person in it" if n == 1 else "the %d people in it" % n))
    d.execute("DELETE FROM club_roles WHERE id=?", (role_id,))


# ---- New threads (D-081): a chat for the roles ticked, channel th:<slug>; optionally asked from Ask the group ----
def custom_threads(d):
    try:
        return d.execute("SELECT slug, title FROM chat_channels WHERE kind='thread' ORDER BY title").fetchall()
    except Exception:
        return []


def board_name(d):
    """The Board role's label (D-082: it can be renamed, e.g. Leadership, never removed)."""
    try:
        r = d.execute("SELECT name FROM club_roles WHERE builtin='board'").fetchone()
    except Exception:
        r = None
    return r[0] if r else "Board"


def all_threads(d):
    """(key, title, ask title): the coaches and board chats, then the group's new threads (key th:<slug>).
    The board chat follows the Board role's label."""
    b = board_name(d)
    builtins = [("coaches", "Coaches chat", "Ask the coaches"), ("board", "%s chat" % b, "Ask the %s" % b.lower())]
    return builtins + [("th:" + r["slug"], r["title"], "Ask %s" % r["title"]) for r in custom_threads(d)]


def thread_rules(d, key):
    import json
    if not key.startswith("th:"):
        return {}
    try:
        row = d.execute("SELECT rules FROM chat_channels WHERE slug=? AND kind='thread'", (key[3:],)).fetchone()
        return json.loads(row[0] or "{}") if row else {}
    except Exception:
        return {}


def thread_title(d, key):
    return next((t for k, t, _a in all_threads(d) if k == key), "")


def people_in(d, key, kind="chat"):
    return [m for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,1)=1")
            if in_thread(d, m, key, kind)]


def my_threads(d, m, kind="chat"):
    """New threads this member is in (kind='chat') or asked in (kind='asked')."""
    return [(k, t) for k, t, _a in all_threads(d) if k.startswith("th:") and in_thread(d, m, k, kind)]


def askable_threads(d):
    """New threads someone can be asked in: at least one role ticked to answer."""
    out = []
    for k, t, a in all_threads(d):
        if k.startswith("th:") and d.execute("SELECT 1 FROM role_threads WHERE thread=? AND asked=1", (k,)).fetchone():
            out.append((k, t, a))
    return out


def _rules(about, open_):
    import json
    return json.dumps({"about": " ".join((about or "").split())[:80], "open": bool(open_)})


def create_thread(d, title, by, about="", open_=False):
    import re, datetime
    title = " ".join((title or "").split())[:40]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    if len(title) < 2 or not slug:
        raise ValueError("Name the thread.")
    if slug in ("coaches", "board") or d.execute("SELECT 1 FROM chat_channels WHERE slug=? AND kind!='thread_deleted'", (slug,)).fetchone():
        raise ValueError("There's already a chat called %s." % title)
    base, n = slug, 2
    while d.execute("SELECT 1 FROM chat_channels WHERE slug=?", (slug,)).fetchone():  # a deleted thread keeps its name's slug
        slug = "%s-%d" % (base[:36], n); n += 1
    d.execute("INSERT INTO chat_channels(slug, title, kind, created_by, created_at, rules) VALUES(?,?,'thread',?,?,?)",
              (slug, title, by, datetime.datetime.now(datetime.timezone.utc).isoformat(), _rules(about, open_)))
    return "th:" + slug


def rename_thread(d, key, title, about="", open_=False):
    title = " ".join((title or "").split())[:40]
    if len(title) < 2:
        raise ValueError("Name the thread.")
    d.execute("UPDATE chat_channels SET title=?, rules=? WHERE slug=? AND kind='thread'", (title, _rules(about, open_), key[3:]))


def delete_thread(d, key):
    """Deleting a thread takes it out of Chat and Threads for everyone; its messages and settings are kept (D-081)."""
    d.execute("UPDATE chat_channels SET kind='thread_deleted' WHERE slug=? AND kind='thread'", (key[3:],))
