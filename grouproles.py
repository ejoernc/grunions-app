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
            ("", "Part-time coach", "coach", 0), ("admin", "Admin", "admin", 0))


def ensure(d):
    """Additive: the roles table, seeded once with the defaults, and part-time coaches (coach_lite) moved onto it."""
    d.execute("""CREATE TABLE IF NOT EXISTS club_roles(id INTEGER PRIMARY KEY, name TEXT NOT NULL, access TEXT NOT NULL DEFAULT 'member',
        coach_pass INTEGER NOT NULL DEFAULT 0, builtin TEXT NOT NULL DEFAULT '', sort INTEGER NOT NULL DEFAULT 0)""")
    if d.execute("SELECT COUNT(*) FROM club_roles").fetchone()[0]:
        return
    for i, (key, name, access, coach_pass) in enumerate(DEFAULTS):
        d.execute("INSERT INTO club_roles(name, access, coach_pass, builtin, sort) VALUES(?,?,?,?,?)", (name, access, coach_pass, key, i))
    part = d.execute("SELECT id FROM club_roles WHERE builtin='' AND access='coach' AND coach_pass=0").fetchone()
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    if part and "coach_lite" in cols and "role_id" in cols:
        d.execute("UPDATE members SET role_id=? WHERE role='coach' AND COALESCE(coach_lite,0)=1 AND COALESCE(is_admin,0)=0", (part[0],))


def all_roles(d):
    return d.execute("SELECT * FROM club_roles ORDER BY sort, id").fetchall()


def get(d, role_id):
    return d.execute("SELECT * FROM club_roles WHERE id=?", (role_id,)).fetchone()


def access_of(m):
    """What a member can do, from the columns every check reads."""
    if m["is_admin"]:
        return "admin"
    return "coach" if (m["role"] or "") == "coach" else "member"


def _lite(m):
    return bool("coach_lite" in m.keys() and m["coach_lite"])


def effective(d, m, roles=None):
    """The role a member holds. members.role_id when it still matches their access; otherwise the default role for
    that access (a coach without the pass falls to the first coach role without it)."""
    roles = roles if roles is not None else all_roles(d)
    access = access_of(m)
    rid = m["role_id"] if "role_id" in m.keys() else None
    for r in roles:
        if r["id"] == rid and r["access"] == access and (access != "coach" or bool(r["coach_pass"]) != _lite(m)):
            return r
    same = [r for r in roles if r["access"] == access and (access != "coach" or bool(r["coach_pass"]) != _lite(m))]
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
    if r["access"] == "admin":
        d.execute("UPDATE members SET is_admin=1, role_id=? WHERE id=?", (r["id"], member_id))
    elif r["access"] == "coach":
        d.execute("UPDATE members SET role='coach', is_admin=0, coach_lite=?, role_id=? WHERE id=?", (0 if r["coach_pass"] else 1, r["id"], member_id))
    else:
        d.execute("UPDATE members SET role='athlete', is_admin=0, coach_lite=0, role_id=? WHERE id=?", (r["id"], member_id))
    return r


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
