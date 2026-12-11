"""Join a group (docs/features/join-groups.md, D-068 – D-076): pick one or more groups, check a private group's
6-digit code before it's added, one account form creates a member in each group's own database, a group's link
opens step 2, and Grunions' database is the default group and keeps working."""
import os
import re
import tempfile

_dir = tempfile.mkdtemp()
os.environ["GRUNIONS_DB"] = os.path.join(_dir, "grunions.db")
os.environ["REGULARS_PLATFORM_DB"] = os.path.join(_dir, "regulars.db")
os.environ["REGULARS_DEMO_GROUPS"] = "1"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import sqlite3
import app as A
import platform_groups


def csrf(c, path):
    return re.search(r'name="?csrf"? value="([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


def _account(c, email, first="Ana"):
    return c.post("/join", data=dict(csrf=csrf(c, "/login"), first=first, last="Kim", email=email, phone="1",
                                     birth_date="1990-04-12", gender_identity="woman"))


def _member(path, email):
    con = sqlite3.connect(path)
    try:
        return con.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()
    finally:
        con.close()


def _group_path(slug):
    con = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    try:
        return platform_groups.get(con, slug)["db_file"]
    finally:
        con.close()


def test_pick_lists_only_listed_groups_and_searches_them():
    c = A.app.test_client()
    page = c.get("/join").get_data(as_text=True)
    assert "Join a group" in page and "Pick one or more. You can join more later." in page
    assert "Surf City Masters" in page and "Harbor Seals" in page and "Bay Club Polo" not in page  # private: code only
    assert "Have a code?" in page and "data-join-search" in page and "Already a member?" in page


def test_wrong_code_says_so_and_adds_nothing():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="code", code="111 111")).get_data(as_text=True)
    assert "No group with that code. Check it with the group." in page and "Bay Club Polo" not in page


def test_right_code_shows_the_group_then_adds_it_checked():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="code", code="482 107")).get_data(as_text=True)
    assert "Is this your group?" in page and "Bay Club Polo" in page and "rg-gcard" in page and ">Private<" in page
    assert "Masters water polo for adults in San Diego." in page and "Code 482 107" in page
    page = c.post("/join", data=dict(csrf=tok, action="add", slug="bay-club-polo")).get_data(as_text=True)
    assert "Bay Club Polo added · add another code" in page
    assert re.search(r'value="?bay-club-polo"?[^>]*checked', page)
    assert "Next · 1" in page


def test_a_private_group_cannot_be_added_without_its_code():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    page = c.post("/join", data=dict(csrf=tok, action="add", slug="bay-club-polo")).get_data(as_text=True)
    assert "Bay Club Polo" not in page
    r = c.post("/join", data=dict(csrf=tok, action="next", groups="bay-club-polo"))
    assert r.status_code == 200 and "Bay Club Polo" not in r.get_data(as_text=True)
    assert c.get("/join/bay-club-polo").status_code == 404
    assert c.get("/join/bay-club-polo?code=482107").status_code == 302


def test_one_account_form_joins_two_groups_in_their_own_databases():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    r = c.post("/join", data=dict(csrf=tok, action="next", groups=["grunions", "surf-city-masters"]))
    assert r.headers["Location"].endswith("/join?step=account")
    page = c.get("/join?step=account").get_data(as_text=True)
    assert "Join 2 groups" in page and "Surf City Masters" in page and page.count("rg-crest") >= 2
    _account(c, "two.groups@example.com")
    assert _member(A.DB, "two.groups@example.com")
    assert _member(_group_path("surf-city-masters"), "two.groups@example.com")
    con = platform_groups.connect(os.environ["REGULARS_PLATFORM_DB"])
    assert {r["slug"] for r in platform_groups.groups_for(con, "two.groups@example.com")} == {"grunions", "surf-city-masters"}
    con.close()


def test_a_groups_link_opens_step_two_for_that_group():
    c = A.app.test_client()
    r = c.get("/join/harbor-seals")
    assert r.headers["Location"].endswith("/join?step=account")
    page = c.get("/join?step=account").get_data(as_text=True)
    assert "Join Harbor Seals" in page and "name=\"birth_date\"" in page
    _account(c, "seal@example.com", "Sam")
    assert _member(_group_path("harbor-seals"), "seal@example.com") and not _member(A.DB, "seal@example.com")


def test_under_18_stores_nothing_in_any_group():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    c.post("/join", data=dict(csrf=tok, action="next", groups=["grunions", "harbor-seals"]))
    kid = A.today_pt().replace(year=A.today_pt().year - 17).isoformat()
    page = c.post("/join", data=dict(csrf=tok, first="Kid", last="Young", email="kid2@example.com", phone="1", birth_date=kid)).get_data(as_text=True)
    assert "You must be 18 or older to join" in page
    assert not _member(A.DB, "kid2@example.com") and not _member(_group_path("harbor-seals"), "kid2@example.com")


def test_code_checks_are_limited():
    c = A.app.test_client()
    tok = csrf(c, "/join")
    A._code_hits.clear()
    for _ in range(10):
        c.post("/join", data=dict(csrf=tok, action="code", code="999 999"))
    page = c.post("/join", data=dict(csrf=tok, action="code", code="482 107")).get_data(as_text=True)
    assert "No group with that code" in page and "Is this your group?" not in page
    A._code_hits.clear()
