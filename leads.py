"""Sport leads chats (D-159; Figma A9 · Chat threads · Sport leads chats 328:24811, Volleyball leads 328:24861;
A5 · 1b Sport lead 328:24999; 25b Ask the group · Sport leads 328:25169).

Each sport's leadership (leadership_roles with that sport's program_id: Head coach, Sport admin, ...) has its own chat,
channel lead:<slug>, apart from that sport's coaches chat. Holding a role that's ticked for it puts someone in it.
Admins can read it. When requests are on, members can ask the sport's leads from Ask the group; the roles ticked under
Who answers get them (requests audience lead:<slug>).

Data, additive only, in club_flags:
  lead_chat:<role_id>   role is in its sport's leads chat (default on)
  lead_asked:<role_id>  role answers its sport's leads requests (default on, off for Sport admin, a title only)
  lead_requests:<slug>  Allow requests (default off, so nothing new shows in Ask the group until an admin turns it on)
"""
import leaders

PREFIX = "lead:"


def key(slug):
    return PREFIX + slug


def slug_of(ch):
    return (ch or "")[len(PREFIX):] if (ch or "").startswith(PREFIX) else ""


def program(d, slug):
    import clubadmin
    try:
        return clubadmin.program_by_slug(d, slug)
    except Exception:
        return None


def name(p):
    return (p["public_name"] or p["name"]) if p else ""


def sport_roles(d, program_id):
    try:
        return d.execute("SELECT * FROM leadership_roles WHERE program_id=? ORDER BY sort, id", (program_id,)).fetchall()
    except Exception:
        return []


def role_in(d, r):
    return leaders.flag(d, "lead_chat:%d" % r["id"], "1")


def can_answer(r):
    """Who answers lists every role in the chat but Sport admin, a title (D-157; Figma 328:24861)."""
    return r["permission"] != "sport_admin"


def role_asked(d, r):
    return can_answer(r) and role_in(d, r) and leaders.flag(d, "lead_asked:%d" % r["id"], "1")


def requests_on(d, slug):
    return leaders.flag(d, "lead_requests:" + slug, "0")


def people(d, program_id, kind="chat"):
    """Active members holding a role of this sport that's in the chat (kind='chat') or answers requests ('asked')."""
    test = role_asked if kind == "asked" else role_in
    ids = [r["id"] for r in sport_roles(d, program_id) if test(d, r)]
    if not ids:
        return []
    return d.execute("""SELECT DISTINCT m.* FROM leadership_members lm JOIN members m ON m.id=lm.member_id
        WHERE lm.role_id IN (%s) AND COALESCE(m.role,'')!='system' AND COALESCE(m.joined,1)=1 AND m.removed_at IS NULL
        ORDER BY m.id""" % ",".join("?" * len(ids)), ids).fetchall()


def is_in(d, m, slug, kind="chat"):
    p = program(d, slug)
    return bool(m and p and any(x["id"] == m["id"] for x in people(d, p["id"], kind)))


def sports(d):
    """Sports that have a leads chat: at least one role, someone holding a role that's in it."""
    import clubadmin
    try:
        progs = clubadmin.programs(d)
    except Exception:
        return []
    return [p for p in progs if people(d, p["id"])]


def sports_of(d, m, kind="chat"):
    return [p for p in sports(d) if any(x["id"] == m["id"] for x in people(d, p["id"], kind))] if m else []


def askable(d):
    """Sports whose leads take requests: Allow requests on and someone to answer."""
    return [p for p in sports(d) if requests_on(d, p["slug"]) and people(d, p["id"], "asked")]


def summary(d, program_id):
    """Chat threads row line: the roles in it, then the ones asked (as the other threads read)."""
    rs = sport_roles(d, program_id)
    inn = [r["name"] for r in rs if role_in(d, r)]
    p = d.execute("SELECT slug FROM programs WHERE id=?", (program_id,)).fetchone()
    asked = [r["name"] for r in rs if role_asked(d, r)] if p and requests_on(d, p["slug"]) else []
    return (", ".join(inn) or "No roles yet") + ((" · asked: " + ", ".join(asked)) if asked else "")


def save(d, p, chat_ids, asked_ids, requests):
    """Roles in it, Allow requests and Who answers, from the settings page. Answering needs being in it; with
    requests on and nobody ticked, everyone in it answers (as the other threads do, D-092)."""
    rs = sport_roles(d, p["id"])
    chat_ids = {str(x) for x in chat_ids}
    answerers = {str(r["id"]) for r in rs if can_answer(r)} & chat_ids
    asked_ids = {str(x) for x in asked_ids} & answerers if requests else set()
    if requests and not asked_ids:
        asked_ids = answerers
    for r in rs:
        leaders.set_flag(d, "lead_chat:%d" % r["id"], str(r["id"]) in chat_ids)
        if requests:
            leaders.set_flag(d, "lead_asked:%d" % r["id"], str(r["id"]) in asked_ids)
    leaders.set_flag(d, "lead_requests:" + p["slug"], bool(requests))
