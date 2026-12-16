"""Eli, Dec 16, 2026: Staff notes opened behind the person drawer. The Season row was a plain link, so tapping it left
the drawer for the full page (nav bar showing). It now pushes into the drawer like Check insurance and sport roles:
the drawer's own Back returns to the profile, and the footer is Back · Save."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "notes-admin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        for first, role in (("Cora", "coach"), ("Ana", "athlete")):
            d.execute("INSERT INTO members(first, last, email, role, joined) VALUES(?, 'Sn', ?, ?, 1)", (first, "%s.sn@example.com" % first.lower(), role))
        d.commit()
        return {r["first"]: r["id"] for r in d.execute("SELECT id, first FROM members")}


IDS = _setup()


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def test_staff_notes_row_pushes_into_the_person_drawer():
    html = _as(IDS["Cora"]).get("/chat/person/%d?sheet=1" % IDS["Ana"]).get_data(as_text=True)
    row = re.search(r'<a class=rg-psrow href="/members/%d/notes"([^>]*)>' % IDS["Ana"], html)
    assert row, "no Staff notes row"
    assert "data-push" in row.group(1)


def test_staff_notes_view_is_a_pushed_view_with_back_and_save():
    c = _as(IDS["Cora"])
    view = c.get("/members/%d/notes?sheet=1" % IDS["Ana"], headers={"Referer": "http://localhost/members"}).get_data(as_text=True)
    assert "<html" not in view.lower()  # a view for the drawer, not a page with the nav bar
    assert '<form method=post action="/members/%d/notes" class=rg-pushform>' % IDS["Ana"] in view
    foot = view.split("class=rg-shfoot", 1)[1]
    assert 'class="rg-btn secondary" data-sheet-back>Back</button>' in foot and '>Save</button>' in foot
    token = re.search(r'name=csrf value="([^"]+)"', view).group(1)
    r = c.post("/members/%d/notes" % IDS["Ana"], data={"csrf": token, "notes": "Prefers left side", "back": "/members"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/members")
    with A.app.app_context():
        assert A.db().execute("SELECT staff_notes FROM members WHERE id=?", (IDS["Ana"],)).fetchone()[0] == "Prefers left side"


def test_members_cannot_open_staff_notes():
    assert _as(IDS["Ana"]).get("/members/%d/notes?sheet=1" % IDS["Ana"]).status_code == 403
