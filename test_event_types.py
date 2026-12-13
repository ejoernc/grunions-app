"""D-116: each sport names its own event types (Open Water: Meetup). Run: python3 -m pytest -q test_event_types.py"""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "eli@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin


def token(browser, path="/profile"):
    return re.search(r'name=csrf value="([^"]+)"', browser.get(path).get_data(as_text=True)).group(1)


def join(browser, first, last, email):
    page = browser.get("/join").get_data(as_text=True)
    t = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    browser.post("/join", data=dict(birth_date="1990-03-04", csrf=t, first=first, last=last, email=email, phone="555-0100"))


def admin():
    b = A.app.test_client()
    join(b, "Eli", "Admin", "eli@example.com")
    with A.app.app_context():
        clubadmin.ensure(A.db())
        A.db().execute("UPDATE programs SET active=1 WHERE slug IN ('open-water','water-polo')")
        A.db().commit()
    return b


def test_open_water_names_its_practice_meetup_and_it_shows_everywhere():
    b = admin()
    path = "/manage/club/programs/open-water/event-types"
    page = b.get(path).get_data(as_text=True)
    assert ">Practice<" in page and "Counts as a practice" in page and "Add type" not in page  # all three kinds already named
    b.post(path, data={"csrf": token(b, path), "kind": "scrimmage", "action": "remove"})
    b.post(path, data={"csrf": token(b, path), "kind": "game", "action": "remove"})
    r = b.post(path, data={"csrf": token(b, path), "kind": "practice", "name": "Meetup", "action": "save"})
    assert r.status_code == 302
    page = b.get(path).get_data(as_text=True)
    assert ">Meetup<" in page and "Counts as a practice" in page and "Counts as a scrimmage" not in page
    assert "Add type" in page and 'name="kind" value="scrimmage"' in page  # the free kinds can come back
    assert "Remove type" not in page  # the last type can't go
    hub = b.get("/manage/club/programs/open-water").get_data(as_text=True)
    assert "Event types" in hub and "Meetup" in hub
    with A.app.app_context():
        d = A.db()
        pid = d.execute("""INSERT INTO practices(date,start,end,location,activity_type,sport) VALUES(?,?,?,?,?,?)""",
                        (A.today_pt().isoformat(), "07:00", "08:00", "Mothers Beach", "practice", "Open Water Swimming")).lastrowid
        d.commit()
        p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    with A.app.test_request_context("/"):
        assert A.practice_title(p) == "Open Water Swimming Meetup"
        assert A.row_word(p) == "Meetup"
        assert A.reminder_subject(p).startswith("Open Water Swimming meetup today")
    practice = b.get("/practices/%d" % pid).get_data(as_text=True)
    assert "Open Water Swimming · Meetup" in practice and "Open Water Swimming Meetup" in practice and "Open Water Swimming · Practice" not in practice
    with A.app.test_request_context("/"):
        new = str(A.create_html(A.db()))
    box = new.split('data-in="Open Water Swimming"', 1)[1].split("</div></div>", 1)[0]
    assert ">Meetup<" in box and ">Scrimmage<" not in box and "rg-chipset" in box  # one type: a chip, like Figma
    wp = new.split('data-in="Water Polo"', 1)[1].split("</div></div>", 1)[0]
    assert ">Practice<" in wp and ">Scrimmage<" in wp and ">Game<" in wp
    with A.app.test_request_context("/"):
        schedule, _lineup = A.manage_activity_lists(A.db())
    assert any(item["title"] == "Open Water Swimming Meetup" for item in schedule)  # still on Schedule, not Lineup


def test_names_must_be_unique_and_one_type_stays():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        prog = clubadmin.program_by_slug(d, "water-polo")
        try:
            clubadmin.save_event_types(d, prog, {"practice": "Swim", "game": "swim"})
            assert False
        except ValueError as exc:
            assert "own name" in str(exc)
        try:
            clubadmin.save_event_types(d, prog, {})
            assert False
        except ValueError as exc:
            assert "at least one" in str(exc)
        assert clubadmin.kind_name(d, "Water Polo", "game") == "Game"
