"""Copy every group sees uses that group's own name, not "Grunions" (roadmap live problem 2, Dec 14, 2026).
org_short() is "Grunions" in Grunions and the group's full name anywhere else.
Run: .venv/bin/python -m pytest -q test_group_name_copy.py"""
import os, re, tempfile
_dir = tempfile.mkdtemp()
os.environ["GRUNIONS_DB"] = os.path.join(_dir, "grunions.db")
os.environ["REGULARS_PLATFORM_DB"] = os.path.join(_dir, "regulars.db")
os.environ["REGULARS_DEMO_GROUPS"] = "1"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
import app as A
import platform_groups

SLUG, NAME = "harbor-seals", "Harbor Seals"


def csrf(c, path):
    return re.search(r'(?:name="?csrf"? value=|const CSRF=)"([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


def _person(email, first, admin):
    with A.app.test_request_context():
        conn = A.open_group_db(SLUG)
        conn.execute("INSERT INTO members(first,last,email,phone,is_admin,joined) VALUES(?,?,?,?,?,1)",
                     (first, "Seal", email, "7145550100", 1 if admin else 0))
        conn.commit()
        mid = conn.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()[0]
        conn.close()
    pf = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    platform_groups.link_person(pf, email, SLUG, mid); pf.commit(); pf.close()
    return mid


ADMIN = _person("seal.admin@example.com", "Ada", True)
MEMBER = _person("seal.member@example.com", "Mo", False)


def as_admin():
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"], s["group"] = ADMIN, SLUG
    return c


def test_org_short_is_the_whole_name_outside_grunions():
    with A.app.test_request_context():
        assert A.org_short() == "Grunions"
    with A.app.test_request_context("/?g=" + SLUG):
        A.session["group"] = SLUG
        assert A.org_short() == NAME


def test_chat_says_the_groups_name():
    c = as_admin()
    page = c.get("/chat").get_data(as_text=True)
    assert "%s · team" % NAME in page and "Grunions · team" not in page
    assert "Grunions Aquatics" not in page and "Aquatics" not in page
    sheet = c.get("/chat?sheet=channel").get_data(as_text=True)
    assert "%s · official team chat" % NAME in sheet and "Grunions · official team chat" not in sheet


def test_person_sheet_and_remove_say_the_groups_name():
    c = as_admin()
    sheet = c.get("/profile/%d" % MEMBER, follow_redirects=True).get_data(as_text=True)
    assert "Remove from %s" % NAME in sheet and "Role on %s" % NAME in sheet and "Remove from Grunions" not in sheet
    c.post("/profile/%d/remove" % MEMBER, data={"csrf": csrf(c, "/settings")})
    assert "Removed from %s. Their account stays." % NAME in c.get("/manage").get_data(as_text=True)


def test_sign_in_email_names_the_group():
    sent = []
    real, smtp = A.send_email, dict(A.SMTP)
    A.send_email = lambda to, subject, text, **kw: sent.append((to, subject, text))
    A.SMTP.update({k: "x" for k in A.SMTP})
    try:
        with A.app.test_request_context("/login", method="POST"):
            A.send_link("seal.member@example.com")
    finally:
        A.send_email = real; A.SMTP.clear(); A.SMTP.update(smtp)
    assert sent and sent[0][1] == "Your %s login link" % NAME
    assert "sign in to %s" % NAME in sent[0][2] and "Grunions" not in sent[0][2]
