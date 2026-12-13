"""D-119: Possible duplicates and a merge that moves everything, with Undo. Run: python3 -m pytest -q test_merge_people.py"""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "eli@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import mergepeople

_ADMIN = []


def token(b, path="/profile"):
    return re.search(r'name=csrf value="([^"]+)"', b.get(path).get_data(as_text=True)).group(1)


def join(b, first, last, email, phone):
    page = b.get("/join").get_data(as_text=True)
    t = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    b.post("/join", data=dict(birth_date="1990-03-04", csrf=t, first=first, last=last, email=email, phone=phone))


def admin():
    if not _ADMIN:
        b = A.app.test_client()
        join(b, "Eli", "Admin", "eli@example.com", "555-0199")
        _ADMIN.append(b)
    return _ADMIN[0]


def mid_of(email):
    with A.app.app_context():
        return A.db().execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]


def test_duplicates_merge_moves_history_and_undo_restores_it():
    b = admin()
    join(A.app.test_client(), "Jane", "Doe", "jane.doe@gmail.com", "(714) 555-0101")
    join(A.app.test_client(), "Jane", "D.", "jd.swims@icloud.com", "714-555-0101")
    join(A.app.test_client(), "Sam", "Friend", "sam@example.com", "555-0177")
    kept, other, sam = mid_of("jane.doe@gmail.com"), mid_of("jd.swims@icloud.com"), mid_of("sam@example.com")
    with A.app.app_context():
        d = A.db()
        p1 = d.execute("INSERT INTO practices(date,start,end,location) VALUES('2026-11-01','19:00','20:30','Pool A')").lastrowid
        p2 = d.execute("INSERT INTO practices(date,start,end,location) VALUES('2026-11-08','19:00','20:30','Pool B')").lastrowid
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (p1, other))
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (p2, other))
        d.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (p2, kept))  # both answered p2
        d.execute("INSERT INTO checkins(member_id, practice_date) VALUES(?, '2026-11-01')", (other,))
        dm = A.dm_channel(other, sam)
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (other, "see you there", dm))
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (sam, "cool", dm))
        d.commit()
        pairs = mergepeople.candidates(d)
    assert any({c["keep"]["id"], c["other"]["id"]} == {kept, other} and "same phone" in c["why"] for c in pairs)
    people = b.get("/members").get_data(as_text=True)
    assert "Possible duplicates" in people and "1 pair · same phone" in people and ">Review<" in people
    sheet = b.get("/chat/person/%d?sheet=1" % kept).get_data(as_text=True)
    assert "Possible duplicate" in sheet and "Jane D. · same phone" in sheet
    merge = b.get("/members/merge?keep=%d&other=%d&sheet=1" % (kept, other)).get_data(as_text=True)
    assert "Merge into Jane Doe" in merge and "Keep name" in merge and "Keep email" in merge and "Keep photo" not in merge
    assert "Moves to Jane Doe" in merge and "2 Going answers, 1 check-in and 1 chat" in merge and "Undo for 30 days" in merge
    assert ">Not the same<" in merge and ">Merge<" in merge
    b.post("/members/merge", data={"csrf": token(b), "keep": kept, "other": other, "keep_name": "kept", "keep_email": "other", "action": "merge"})
    with A.app.app_context():
        d = A.db()
        k = d.execute("SELECT * FROM members WHERE id=?", (kept,)).fetchone()
        o = d.execute("SELECT * FROM members WHERE id=?", (other,)).fetchone()
        assert k["email"] == "jd.swims@icloud.com" and k["first"] == "Jane" and k["last"] == "Doe"
        assert o["team_status"] == "merged" and o["joined"] == 0 and o["email"].startswith("merged-")
        assert d.execute("SELECT COUNT(*) FROM rsvps WHERE member_id=?", (kept,)).fetchone()[0] == 2  # p1 moved; p2 already theirs
        assert d.execute("SELECT COUNT(*) FROM rsvps WHERE member_id=?", (other,)).fetchone()[0] == 1  # the clash stays, nothing deleted
        assert d.execute("SELECT COUNT(*) FROM checkins WHERE member_id=?", (kept,)).fetchone()[0] == 1
        new_dm = A.dm_channel(kept, sam)
        assert d.execute("SELECT COUNT(*) FROM messages WHERE channel=?", (new_dm,)).fetchone()[0] == 2  # the chat with Sam moved
        assert not mergepeople.candidates(d)
        uid = d.execute("SELECT id FROM merge_undos WHERE kept_id=? ORDER BY id DESC", (kept,)).fetchone()[0]
    sheet = b.get("/chat/person/%d?sheet=1" % kept).get_data(as_text=True)
    assert "Merged" in sheet and "undo until" in sheet
    b.post("/members/merge/%d/undo" % uid, data={"csrf": token(b)})
    with A.app.app_context():
        d = A.db()
        assert d.execute("SELECT email FROM members WHERE id=?", (kept,)).fetchone()[0] == "jane.doe@gmail.com"
        o = d.execute("SELECT * FROM members WHERE id=?", (other,)).fetchone()
        assert o["email"] == "jd.swims@icloud.com" and o["joined"] == 1 and (o["team_status"] or "") == ""
        assert d.execute("SELECT COUNT(*) FROM rsvps WHERE member_id=?", (other,)).fetchone()[0] == 2
        assert d.execute("SELECT COUNT(*) FROM messages WHERE channel=?", (dm,)).fetchone()[0] == 2


def test_not_the_same_leaves_the_pair_out():
    b = admin()
    kept, other = mid_of("jane.doe@gmail.com"), mid_of("jd.swims@icloud.com")
    b.post("/members/merge", data={"csrf": token(b), "keep": kept, "other": other, "action": "dismiss"})
    with A.app.app_context():
        assert not mergepeople.candidates(A.db())
    assert "Possible duplicates" not in b.get("/members").get_data(as_text=True)


def test_a_phone_three_people_share_is_not_a_duplicate():
    for i in range(3):
        join(A.app.test_client(), "Fam%d" % i, "Ily", "fam%d@example.com" % i, "555-0300")
    with A.app.app_context():
        assert not any("Fam" in c["keep"]["first"] for c in mergepeople.candidates(A.db()))
